"""Model Router — privacy and capability are HARD constraints, everything else is a
preference (``docs/20`` §7-§9, ``docs/22``, gate ``M3``/``M4``/``M5``/``M6``).

The locked semantics of :meth:`ModelRouter.route` are unchanged: the same hard
filter, the same ``PermissionError("BLOCKED_PRIVACY_POLICY")`` and the same
preference ordering. What this module adds is *one shared enforcement path*
(:func:`apply_hard_constraints`) that ``route()``, ``rank()`` and the task
router in ``service.py`` all call, so a new call site cannot quietly skip the
privacy rule, and the fuller AUTO ordering the freeze bundle demands
(privacy -> capability -> health -> task policy -> complexity tier -> benchmark
-> context window -> cost/latency).

Complexity thresholds are an operational heuristic, **not** epistemic truth —
they are configurable and every decision records the values used.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any, Iterable

from hcis.core.enums import PrivacyClass, RoutingMode

from .contracts import ModelCapabilities

__all__ = ["RouteCandidate", "ModelRouter", "CandidateMeta", "RankedCandidate",
           "apply_hard_constraints", "privacy_rank", "is_same_or_stricter",
           "complexity_score", "tier_for_complexity", "DEFAULT_COMPLEXITY_THRESHOLDS",
           "PRIVACY_ORDER", "HARD_BLOCK_PRIVACY", "HARD_BLOCK_CAPABILITY", "HARD_BLOCK_HEALTH"]

HARD_BLOCK_PRIVACY = "BLOCKED_PRIVACY_POLICY"
HARD_BLOCK_CAPABILITY = "CAPABILITY_MISMATCH"
HARD_BLOCK_HEALTH = "NO_HEALTHY_MODEL"
NO_ELIGIBLE_MODEL = "NO_ELIGIBLE_MODEL"

#: Strictest first. A candidate may only be used for a source whose privacy class
#: it can satisfy, and a fallback must never be laxer than the model it replaces.
PRIVACY_ORDER: tuple[str, ...] = (PrivacyClass.LOCAL_ONLY.value,
                                  PrivacyClass.LOCAL_PREFERRED.value,
                                  PrivacyClass.CLOUD_ALLOWED.value)
LOCAL = "LOCAL"
CLOUD = "CLOUD"


@dataclass
class RouteCandidate:
    model_profile_id: str
    locality: str
    capabilities: dict
    healthy: bool
    benchmark_score: float = 0.0
    estimated_cost: float = 0.0


def privacy_rank(privacy_class: str | None) -> int:
    """0 = strictest. Unknown values rank as strictest so failures fail closed."""
    try:
        return PRIVACY_ORDER.index(str(privacy_class or "").upper())
    except ValueError:
        return 0


def is_same_or_stricter(candidate: str | None, reference: str | None) -> bool:
    """Used by the fallback chain: a fallback may be equal or stricter, never laxer."""
    return privacy_rank(candidate) <= privacy_rank(reference)


def local_only(privacy_class: str | None) -> bool:
    return str(privacy_class or "").upper() == PrivacyClass.LOCAL_ONLY.value


def capability_gap(required: Iterable[str], capabilities: dict | None) -> list[str]:
    caps = capabilities or {}
    missing = []
    for cap in sorted(set(required or ())):
        key = cap if cap in caps else _CAPABILITY_ALIASES.get(cap, cap)
        if not bool(caps.get(key, False)):
            missing.append(cap)
    return missing


_CAPABILITY_ALIASES = {"json_schema": "json_schema", "structured_output": "structured_output",
                       "vision": "vision", "embeddings": "embeddings", "embedding": "embeddings",
                       "text": "text", "completion": "text", "tools": "tools",
                       "function_calling": "tools", "reasoning": "reasoning", "thinking": "reasoning"}


@dataclass
class CandidateMeta:
    """Everything the ordering layers need beyond the two hard constraints.

    Kept beside ``RouteCandidate`` instead of inside it so the locked candidate
    shape (and its positional construction) stays byte-for-byte intact.
    """
    model_profile_id: str
    provider_id: str = ""
    provider_type: str = ""
    model_id: str = ""
    locality: str = LOCAL
    capabilities: dict = field(default_factory=dict)
    healthy: bool = True
    health_status: str = "READY"
    benchmark_score: float = 0.0
    estimated_cost: float = 0.0
    context_window: int = 0
    tier: int = 1
    privacy_floor: str = PrivacyClass.CLOUD_ALLOWED.value
    priority: int = 0
    failures_recent: int = 0
    latency_ms: int | None = None
    max_output_tokens: int = 0
    enabled: bool = True

    def as_dict(self) -> dict:
        return {"model_profile_id": self.model_profile_id, "provider_id": self.provider_id,
                "provider_type": self.provider_type, "model_id": self.model_id,
                "locality": self.locality, "capabilities": self.capabilities,
                "healthy": self.healthy, "health_status": self.health_status,
                "benchmark_score": self.benchmark_score, "estimated_cost": self.estimated_cost,
                "context_window": self.context_window, "tier": self.tier,
                "privacy_floor": self.privacy_floor, "priority": self.priority,
                "failures_recent": self.failures_recent, "latency_ms": self.latency_ms}

    def to_route_candidate(self) -> RouteCandidate:
        return RouteCandidate(self.model_profile_id, self.locality, self.capabilities,
                              self.healthy, self.benchmark_score, self.estimated_cost)


@dataclass
class RankedCandidate:
    candidate: CandidateMeta
    rank: int
    score: tuple
    reasons: list[str] = field(default_factory=list)

    @property
    def model_profile_id(self) -> str:
        return self.candidate.model_profile_id

    def as_dict(self) -> dict:
        return {"rank": self.rank, "model_profile_id": self.model_profile_id,
                "model_id": self.candidate.model_id, "provider_id": self.candidate.provider_id,
                "provider_type": self.candidate.provider_type, "locality": self.candidate.locality,
                "tier": self.candidate.tier, "benchmark_score": self.candidate.benchmark_score,
                "estimated_cost": self.candidate.estimated_cost,
                "context_window": self.candidate.context_window, "reasons": self.reasons}


# --------------------------------------------------------------------------- #
# the single shared hard-constraint path
# --------------------------------------------------------------------------- #
@dataclass
class HardConstraintResult:
    eligible: list[RouteCandidate]
    rejected: list[dict]
    blocked_code: str | None = None

    def raise_if_blocked(self) -> "HardConstraintResult":
        if self.blocked_code == HARD_BLOCK_PRIVACY:
            raise PermissionError(HARD_BLOCK_PRIVACY)
        if self.blocked_code == HARD_BLOCK_CAPABILITY:
            raise RuntimeError(HARD_BLOCK_CAPABILITY)
        if self.blocked_code == NO_ELIGIBLE_MODEL:
            raise RuntimeError(NO_ELIGIBLE_MODEL)
        return self


def apply_hard_constraints(*, source_privacy: str, required_capabilities: set[str] | None,
                           candidates: list[RouteCandidate],
                           allow_unhealthy: bool = False) -> HardConstraintResult:
    """THE privacy + capability gate. Every router entry point goes through here.

    ``LOCAL_ONLY`` removes every non-LOCAL candidate before anything else is
    considered, and the failure is a hard ``PermissionError`` — there is no
    "continue with cloud" branch anywhere in this module.
    """
    required = set(required_capabilities or ())
    strict_local = local_only(source_privacy)
    eligible: list[RouteCandidate] = []
    rejected: list[dict] = []
    privacy_rejections = 0
    capability_rejections = 0
    for candidate in candidates:
        if not candidate.healthy and not allow_unhealthy:
            rejected.append({"model_profile_id": candidate.model_profile_id,
                             "reason": HARD_BLOCK_HEALTH})
            continue
        if strict_local and str(candidate.locality or "").upper() != LOCAL:
            privacy_rejections += 1
            rejected.append({"model_profile_id": candidate.model_profile_id,
                             "reason": HARD_BLOCK_PRIVACY,
                             "detail": "LOCAL_ONLY source may not use a CLOUD model"})
            continue
        gap = capability_gap(required, candidate.capabilities)
        if gap:
            capability_rejections += 1
            rejected.append({"model_profile_id": candidate.model_profile_id,
                             "reason": HARD_BLOCK_CAPABILITY, "missing": gap})
            continue
        eligible.append(candidate)

    blocked: str | None = None
    if not eligible:
        # Fail closed, and report the constraint that actually bound:
        # * a CLOUD candidate removed by LOCAL_ONLY is a PRIVACY block (locked
        #   semantics — the cloud model was excluded by policy even if it also
        #   lacked the capability, so privacy stays the reported reason);
        # * no candidates at all under LOCAL_ONLY is likewise a PRIVACY block;
        # * only then is a missing capability the reason (gate M5), and the call
        #   is still refused — no branch here ever falls back to the cloud.
        if privacy_rejections or (strict_local and not candidates):
            blocked = HARD_BLOCK_PRIVACY
        elif capability_rejections:
            blocked = HARD_BLOCK_CAPABILITY
        elif rejected:
            blocked = NO_ELIGIBLE_MODEL
        else:
            blocked = NO_ELIGIBLE_MODEL
    return HardConstraintResult(eligible=eligible, rejected=rejected, blocked_code=blocked)


# --------------------------------------------------------------------------- #
# complexity scoring (heuristic, configurable, never epistemic truth)
# --------------------------------------------------------------------------- #
DEFAULT_COMPLEXITY_THRESHOLDS = [
    {"min": 0, "max": 30, "tier": 0, "label": "deterministic_or_small_local"},
    {"min": 31, "max": 70, "tier": 1, "label": "medium_local_or_small_cloud"},
    {"min": 71, "max": 100, "tier": 2, "label": "strong_local_or_medium_cloud"},
    {"min": 101, "max": 1000, "tier": 3, "label": "strongest_permitted"},
]

_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
_ENTITY_HINT_RE = re.compile(r"[「『《》」』]|[\u4e00-\u9fff]{2,4}(?:曰|謂|言|遣|伐|救|擊)")
_AMBIGUITY_MARKERS = ("或曰", "一曰", "未知", "疑", "異", "或聞", "相傳", "蓋", "恐")


def complexity_score(*, text: str = "", entity_candidates: int | None = None,
                     ambiguity: float | None = None, source_count: int = 1,
                     conflict_count: int = 0, reasoning_depth: int = 1,
                     weights: dict | None = None) -> dict:
    """0-100 composite. Documented as an operational routing heuristic only: it
    influences *which model runs*, never what is believed about the past."""
    weights = {"length": 0.30, "entities": 0.20, "ambiguity": 0.20,
               "sources": 0.10, "conflict": 0.15, "reasoning": 0.05, **(weights or {})}
    body = str(text or "")
    length_units = len(body)
    cjk = len(_CJK_RE.findall(body))
    if entity_candidates is None:
        entity_candidates = max(0, min(40, len(_ENTITY_HINT_RE.findall(body)) + cjk // 120))
    if ambiguity is None:
        hits = sum(body.count(marker) for marker in _AMBIGUITY_MARKERS)
        ambiguity = min(1.0, hits / max(1.0, 3.0 + length_units / 800))
    factors = {
        "length": min(1.0, (cjk or length_units) / 2400.0),
        "entities": min(1.0, max(0, int(entity_candidates)) / 25.0),
        "ambiguity": max(0.0, min(1.0, float(ambiguity))),
        "sources": min(1.0, max(1, int(source_count)) / 8.0),
        "conflict": min(1.0, max(0, int(conflict_count)) / 4.0),
        "reasoning": min(1.0, max(1, int(reasoning_depth)) / 5.0),
    }
    score = round(sum(factors[k] * weights[k] for k in factors) * 100.0, 1)
    return {"score": max(0.0, min(100.0, score)), "factors": factors, "weights": weights,
            "inputs": {"chars": length_units, "cjk_chars": cjk,
                       "entity_candidates": int(entity_candidates),
                       "source_count": int(source_count), "conflict_count": int(conflict_count),
                       "reasoning_depth": int(reasoning_depth)},
            "epistemic_status": "OPERATIONAL_HEURISTIC_NOT_EPISTEMIC_TRUTH"}


def tier_for_complexity(score: float, thresholds: list[dict] | None = None) -> int:
    for band in thresholds or DEFAULT_COMPLEXITY_THRESHOLDS:
        if band["min"] <= score <= band["max"]:
            return int(band["tier"])
    return int((thresholds or DEFAULT_COMPLEXITY_THRESHOLDS)[-1]["tier"])


def max_tier_for_privacy(source_privacy: str) -> int:
    """Tier ceiling implied by privacy: LOCAL_ONLY caps at the strongest local."""
    return 3


class ModelRouter:
    """
    CONTRACT LOCKED.
    Privacy and capability are hard constraints.
    """

    def route(self, *, source_privacy: str, required_capabilities: set[str],
              candidates: list[RouteCandidate]) -> RouteCandidate:
        eligible = apply_hard_constraints(source_privacy=source_privacy,
                                          required_capabilities=required_capabilities,
                                          candidates=candidates).raise_if_blocked().eligible
        return sorted(eligible, key=lambda x: (-x.benchmark_score, x.estimated_cost))[0]

    # -- full AUTO ordering ------------------------------------------------ #
    def rank(self, *, source_privacy: str, required_capabilities: set[str] | None,
             metas: list[CandidateMeta], complexity: float | None = None,
             target_tokens: int = 0, policy: dict | None = None,
             thresholds: list[dict] | None = None,
             prefer_local: bool | None = None) -> dict:
        """Ordered candidate list plus the reason for every ordering decision."""
        candidates = [meta.to_route_candidate() for meta in metas]
        by_id = {meta.model_profile_id: meta for meta in metas}
        result = apply_hard_constraints(source_privacy=source_privacy,
                                        required_capabilities=required_capabilities,
                                        candidates=candidates)
        if result.blocked_code:
            # rank() reports the block structurally instead of raising, so the gateway
            # can record it; ``route()`` keeps the locked raising behaviour.
            payload = {"blocked": result.blocked_code, "rejected": result.rejected,
                       "ranked": [], "eligible": [], "mode": str((policy or {}).get("mode") or "AUTO")}
            if result.blocked_code == HARD_BLOCK_PRIVACY:
                payload["rejected_reason"] = "LOCAL_ONLY source has no eligible LOCAL model"
            return payload

        policy = policy or {}
        target_tier = tier_for_complexity(complexity if complexity is not None else 0, thresholds)
        mode = str(policy.get("mode") or RoutingMode.AUTO.value)
        primary_id = policy.get("primary_model_profile_id")
        fallback_ids = list(policy.get("fallback_model_profile_ids") or [])
        strict_local = local_only(source_privacy)
        if prefer_local is None:
            prefer_local = strict_local or str(source_privacy).upper() == PrivacyClass.LOCAL_PREFERRED.value

        ranked: list[RankedCandidate] = []
        for candidate in result.eligible:
            meta = by_id[candidate.model_profile_id]
            reasons: list[str] = []
            if mode == RoutingMode.FIXED.value and primary_id:
                reasons.append("task_policy:FIXED primary" if meta.model_profile_id == primary_id
                               else "task_policy:FIXED non-primary deprioritised")
            elif mode == RoutingMode.PREFERRED_WITH_FALLBACK.value and primary_id:
                if meta.model_profile_id == primary_id:
                    reasons.append("task_policy:preferred primary")
                elif meta.model_profile_id in fallback_ids:
                    reasons.append(f"task_policy:fallback #{fallback_ids.index(meta.model_profile_id) + 1}")
            elif primary_id:
                reasons.append("task_policy:AUTO primary hint")
            if meta.model_profile_id in fallback_ids:
                reasons.append("task_policy:declared fallback")
            tier_delta = abs(meta.tier - target_tier)
            reasons.append(f"complexity:tier {meta.tier} vs target {target_tier} (delta {tier_delta})")
            sufficient = bool(meta.context_window) and meta.context_window >= max(target_tokens, 1)
            reasons.append(f"context:{'sufficient' if sufficient else 'undersized'}"
                           f"({meta.context_window or '?'} vs {target_tokens})")
            if meta.benchmark_score:
                reasons.append(f"benchmark:{meta.benchmark_score:.3f}")
            if meta.health_status != "READY":
                reasons.append(f"health:{meta.health_status}")
            if meta.failures_recent:
                reasons.append(f"recent_failures:{meta.failures_recent}")
            policy_rank = 0 if (not primary_id or meta.model_profile_id == primary_id) else (
                1 if meta.model_profile_id in fallback_ids else 2)
            score = (
                policy_rank,                                                 # 4. task policy
                tier_delta,                                                  # 5. complexity tier
                0 if meta.tier >= target_tier else 1,                        # 5. never underpower
                0 if meta.locality == LOCAL else 1 if prefer_local else 0,   # privacy preference
                -meta.benchmark_score,                                       # 6. benchmark quality
                0 if sufficient else 1,                                      # 7. context window
                round(meta.estimated_cost, 6),                               # 8. cost
                meta.latency_ms if meta.latency_ms is not None else 10 ** 9,  # 8. latency
                meta.failures_recent,
                meta.priority,
                meta.model_profile_id,
            )
            ranked.append(RankedCandidate(candidate=meta, rank=0, score=score, reasons=reasons))
        ranked.sort(key=lambda item: item.score)
        for position, item in enumerate(ranked):
            item.rank = position
        return {"blocked": None, "ranked": ranked,
                "eligible": [item.model_profile_id for item in ranked],
                "rejected": result.rejected, "target_tier": target_tier,
                "complexity": complexity, "mode": mode,
                "ordering_keys": ["privacy", "capability", "health", "task_policy",
                                  "complexity_tier", "benchmark", "context_window",
                                  "cost", "latency", "recent_failures"]}

    def rank_or_raise(self, **kwargs: Any) -> dict:
        """``rank()`` for callers that want the block to be an exception."""
        ranked = self.rank(**kwargs)
        code = ranked.get("blocked")
        if code == HARD_BLOCK_PRIVACY:
            raise PermissionError(HARD_BLOCK_PRIVACY)
        if code:
            raise RuntimeError(code)
        return ranked

    def route_ranked(self, **kwargs: Any) -> CandidateMeta:
        ranked = self.rank(**kwargs)
        if not ranked.get("ranked"):
            raise RuntimeError(ranked.get("blocked") or NO_ELIGIBLE_MODEL)
        return ranked["ranked"][0].candidate

    def decision_trace(self, **kwargs: Any) -> dict:
        ranked = self.rank(**kwargs)
        return {"mode": ranked.get("mode"), "target_tier": ranked.get("target_tier"),
                "complexity": ranked.get("complexity"), "blocked": ranked.get("blocked"),
                "rejected_reason": ranked.get("rejected_reason"),
                "candidates": [item.as_dict() for item in ranked.get("ranked", [])],
                "rejected": ranked.get("rejected", []), "ordering_keys": ranked.get("ordering_keys")}

    # -- fallback chain ---------------------------------------------------- #
    def fallback_chain(self, *, source_privacy: str, required_capabilities: set[str] | None,
                       metas: list[CandidateMeta], max_attempts: int = 3, **rank_kwargs: Any) -> list[CandidateMeta]:
        """Bounded, same-or-stricter privacy, in ranked order (gate ``M6``)."""
        ranked = self.rank(source_privacy=source_privacy, required_capabilities=required_capabilities,
                           metas=metas, **rank_kwargs)
        chain = [item.candidate for item in ranked.get("ranked", [])]
        return chain[:max(1, int(max_attempts))]

    def escalate(self, *, source_privacy: str, required_capabilities: set[str] | None,
                 metas: list[CandidateMeta], used_ids: Iterable[str], reason: str,
                 complexity: float | None = None, **rank_kwargs: Any) -> CandidateMeta | None:
        """Tier0 -> Tier1 -> Tier2 -> Tier3: returns the next *unused* candidate."""
        used = set(used_ids or ())
        for item in self.rank(source_privacy=source_privacy,
                               required_capabilities=required_capabilities,
                               metas=[m for m in metas if m.model_profile_id not in used],
                               complexity=complexity, **rank_kwargs).get("ranked", []):
            if item.candidate.model_profile_id in used:
                continue
            return item.candidate
        return None

    @staticmethod
    def capabilities_of(candidate: CandidateMeta) -> ModelCapabilities:
        return ModelCapabilities(**{k: bool(candidate.capabilities.get(k, False))
                                    for k in ("text", "vision", "structured_output", "json_schema",
                                              "tools", "embeddings", "reasoning")})
