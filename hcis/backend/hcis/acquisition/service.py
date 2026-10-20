"""Acquisition queue service (docs/24 §1, §11, §12, §16; gates A2/A4/A7/A8/A9/A10).

This is where the pieces become a pipeline:

::

    query plan → provider search → normalize → dedup → rights decision
        → queue state → (permitted) download to staging → vault hand-off
        → events + audit rows

Invariants enforced here, not merely documented:

* **No download without a rights decision** (A2). ``enqueue_download`` refuses a
  candidate whose ``acquisition_mode`` is not ``AUTO_DOWNLOAD``, and
  ``perform_download`` re-checks the stored decision before touching the network,
  so a hand-edited row cannot smuggle itself past the gate.
* **Job state moves through the locked state machine.** Every Job status change
  goes through ``hcis.workers.job_state.assert_transition``; the additive
  ``AcquisitionState`` pipeline position is validated against its own transition
  table so a skipped stage raises instead of silently jumping.
* **Every state change is an event.** ``AcquisitionEvent`` + ``AuditEvent`` rows
  answer docs/24 §16: why it was searched, where it was found, which connector,
  what rights, why download was allowed, which URL/identifier, what hash.
* **Gap search is three-sided** (A9): confirming, contradicting and independent
  plans are generated together and each is stored with its ``intent``.
* **Vault ingest is not copied here.** :func:`stage_download_bytes` produces
  ``{path, sha256, size}`` and :meth:`AcquisitionService.import_to_vault_handoff`
  hands it to the orchestrator's :class:`SourceVaultService`.

Provider blocks are recorded, not hidden: a 403 or a TLS failure becomes a
``BLOCKED_EXTERNAL`` observation with the measured status code attached to the
run summary and to the provider row.
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import httpx
from sqlalchemy.exc import SQLAlchemyError

from hcis.acquisition import ratelimit
from hcis.acquisition.connectors import ProviderBlockedError, build_all
from hcis.acquisition.contracts import RightsDecision
from hcis.acquisition.dedup import DedupEngine, DedupReport, persistent_identifier
from hcis.acquisition.http_policy import HttpPolicyError, RobotsDisallowedError
from hcis.acquisition.protocols.sparql import SparqlError
from hcis.acquisition.protocols.sru import SruError
from hcis.acquisition.query_planner import (QueryPlan, assert_minimal_outbound, derive_subject,
                                            plan_for_gap, plan_query)
from hcis.acquisition.registry import sync_to_db
from hcis.acquisition.rights import (RightsRefusalError, assert_download_permitted,
                                    decision_to_dict, decision_to_mode, dict_to_decision,
                                    rights_signals)
from hcis.core import crash_boundaries
from hcis.core.enums import AcquisitionMode, JobStatus, PrivacyClass
from hcis.core.enums_ext import (AcquisitionState, ComponentHealth, GapType, RightsStatus)
from hcis.core.versions import build_versions, sha256_of
from hcis.domain.models import AcquisitionCandidate, AuditEvent, Job, SourceVersion
from hcis.domain.models_ext import (AcquisitionEvent, AcquisitionJob, AcquisitionQuery, DedupDecision,
                                   SourceGap, SourceWatch)
from hcis.workers.job_state import assert_transition

STAGING_ENV = "HCIS_ACQUISITION_STAGING"
DEFAULT_STAGING_SUBDIR = "acquisition_staging"
#: PHASE L3.2: the namespace a resolved Library root gets for acquisition staging.
#: The bytes of a download land here -- inside the destination that was chosen -- and
#: never in a directory the request named directly.
STAGING_SUBDIR = "acquisition_staging"
#: An unfinished download keeps this suffix.  Renaming to the final name only happens
#: after the byte count is verified, so a crash cannot leave something that reads as a
#: completed acquisition.
STAGING_PART_SUFFIX = ".part"
#: The ownership record travels *inside* the staged artifact directory, because the
#: directory name is a convenience: after a crash the question is which acquisition
#: these bytes belong to, and that answer must be in the file, not in a path.
STAGING_OWNERSHIP_FILE = "staging.json"
#: the registry speaks in ``LIBRARY_*`` codes; the acquisition API speaks in the
#: destination vocabulary PHASE L3.1 already published.  The mapping is explicit so a
#: reader can see which condition stopped which write, and both codes stay in the event.
DESTINATION_REFUSAL_CODES = {
    "LIBRARY_NOT_FOUND": "TARGET_LIBRARY_UNKNOWN",
    "LIBRARY_ROLE_INVALID": "TARGET_LIBRARY_ROLE_INVALID",
    "LIBRARY_READ_ONLY": "TARGET_LIBRARY_READ_ONLY",
    "LIBRARY_NOT_WRITABLE": "TARGET_LIBRARY_OFFLINE",
    "LIBRARY_UNAVAILABLE": "TARGET_LIBRARY_DETACHED",
    "LIBRARY_IDENTITY_MISMATCH": "TARGET_LIBRARY_IDENTITY_MISMATCH",
    "LIBRARY_TARGET_UNRESOLVED": "TARGET_LIBRARY_UNRESOLVED",
}


def destination_domain_code(resolver_code: str, library_status: str | None) -> str:
    """The refusal's own domain code, given what the *registry row* said.

    PHASE L3.3-a moved the reachability check ahead of the status check (Owner §4: an
    unplugged volume must not be reported as an identity problem), which means one resolver
    code now covers several operator-distinct situations.  They stay distinct *here*, where
    the recorded status is in hand, instead of being bought back by reordering the checks --
    and the statuses are not flattened into one another: a volume the registry still calls
    ONLINE with no mount is a surprise (DETACHED), one it already carries as OFFLINE is a
    known-absent drive, and UNAVAILABLE / DEGRADED say something else again.

    ``DEGRADED`` reports UNAVAILABLE while the structured detail keeps ``library_status``
    and ``registry_status`` so the degraded fact is not lost behind the code.
    """
    if resolver_code == "LIBRARY_UNAVAILABLE":
        return {"OFFLINE": "TARGET_LIBRARY_OFFLINE",
                "UNAVAILABLE": "TARGET_LIBRARY_UNAVAILABLE",
                "DEGRADED": "TARGET_LIBRARY_UNAVAILABLE"}.get(
            str(library_status or "").upper(), "TARGET_LIBRARY_DETACHED")
    return DESTINATION_REFUSAL_CODES.get(resolver_code, "DESTINATION_REFUSED")


#: statuses that mean "the institution requires access control we must not bypass"
AUTH_REQUIRED_STATUSES = frozenset({RightsStatus.LOGIN_REQUIRED.value,
                                   RightsStatus.SUBSCRIPTION_REQUIRED.value,
                                   RightsStatus.PAYWALL.value, RightsStatus.CAPTCHA.value})


# --------------------------------------------------------------------------- #
# state machine
# --------------------------------------------------------------------------- #
ACQUISITION_TRANSITIONS: dict[AcquisitionState, set[AcquisitionState]] = {
    AcquisitionState.DISCOVERING: {AcquisitionState.CANDIDATE, AcquisitionState.FAILED,
                                   AcquisitionState.DISCOVERY_ONLY, AcquisitionState.BLOCKED_RIGHTS,
                                   AcquisitionState.BLOCKED_AUTH},
    AcquisitionState.CANDIDATE: {AcquisitionState.RIGHTS_CHECK, AcquisitionState.FAILED,
                                 AcquisitionState.DISCOVERY_ONLY},
    AcquisitionState.RIGHTS_CHECK: {AcquisitionState.QUEUED_DOWNLOAD, AcquisitionState.DISCOVERY_ONLY,
                                    AcquisitionState.BLOCKED_RIGHTS, AcquisitionState.BLOCKED_AUTH,
                                    AcquisitionState.FAILED},
    AcquisitionState.QUEUED_DOWNLOAD: {AcquisitionState.DOWNLOADING, AcquisitionState.FAILED,
                                       AcquisitionState.BLOCKED_RIGHTS, AcquisitionState.BLOCKED_AUTH},
    AcquisitionState.DOWNLOADING: {AcquisitionState.IMPORTING, AcquisitionState.FAILED,
                                   AcquisitionState.BLOCKED_RIGHTS, AcquisitionState.BLOCKED_AUTH},
    AcquisitionState.IMPORTING: {AcquisitionState.READY, AcquisitionState.FAILED},
    AcquisitionState.READY: set(),
    AcquisitionState.DISCOVERY_ONLY: set(),
    AcquisitionState.BLOCKED_RIGHTS: {AcquisitionState.RIGHTS_CHECK},
    AcquisitionState.BLOCKED_AUTH: {AcquisitionState.RIGHTS_CHECK},
    AcquisitionState.FAILED: {AcquisitionState.DISCOVERING, AcquisitionState.QUEUED_DOWNLOAD},
}

#: how the additive pipeline position pairs with the locked Job status
STATE_TO_JOB_STATUS: dict[AcquisitionState, JobStatus] = {
    AcquisitionState.DISCOVERING: JobStatus.RUNNING,
    AcquisitionState.CANDIDATE: JobStatus.RUNNING,
    AcquisitionState.RIGHTS_CHECK: JobStatus.RUNNING,
    AcquisitionState.QUEUED_DOWNLOAD: JobStatus.RUNNING,
    AcquisitionState.DOWNLOADING: JobStatus.RUNNING,
    AcquisitionState.IMPORTING: JobStatus.RUNNING,
    AcquisitionState.READY: JobStatus.SUCCEEDED,
    AcquisitionState.DISCOVERY_ONLY: JobStatus.SUCCEEDED,
    AcquisitionState.BLOCKED_RIGHTS: JobStatus.DEGRADED,
    AcquisitionState.BLOCKED_AUTH: JobStatus.DEGRADED,
    AcquisitionState.FAILED: JobStatus.FAILED,
}

#: a provider-side block (rights, access control, unreachable) is an external gate
EXTERNAL_BLOCK_STATES = {AcquisitionState.BLOCKED_RIGHTS, AcquisitionState.BLOCKED_AUTH}


from hcis.adapters.derived_dirs import DerivedDirUnresolvedError

class AcquisitionFlowError(RuntimeError):
    pass


class JobNotFoundError(KeyError):
    """No such acquisition job -- a question the API can answer, not a server fault.

    RC1-STO-8.  Subclasses :class:`KeyError` because that is what the session lookup
    already produced and what every existing caller catches; it is *named* so the route
    can answer ``404 JOB_NOT_FOUND`` for exactly this case.  The distinction matters in
    both directions: a bare ``except KeyError`` around the whole handoff would also
    catch a ``KeyError`` raised deep inside the vault write and report a job that *does*
    exist as missing, which is worse evidence than the 500 it replaced.
    """

    code = "JOB_NOT_FOUND"

    def __init__(self, job_id: str):
        super().__init__(job_id)
        self.job_id = str(job_id)


class StagedFileMissing(FileNotFoundError):
    """There are no staged bytes to hand off -- answered without naming where they are.

    RC1-L33-1 (same family as RC1-L32-6).  The refusal used to interpolate
    ``download_path`` into its message, and the route put that message in the HTTP body
    and the ledger detail -- so an absolute path inside the operator's staging area,
    drive letter and all, left the product on every job that had no bytes.  The caller's
    question is "why is there nothing to import", and the answer is a *shape*: absent,
    relative, or absolute, plus a length.  Those distinguish every real case without
    disclosing a location the caller is not entitled to.
    """

    code = "STAGED_FILE_MISSING"

    def __init__(self, job_id: str, download_path: str | None):
        raw = download_path
        shape = ("ABSENT" if raw is None or not str(raw).strip()
                 else "ABSOLUTE_WITH_DRIVE" if re.match(r"^[A-Za-z]:[\\/]", str(raw))
                 else "ABSOLUTE_PATH" if str(raw).startswith(("/", "\\\\"))
                 else "RELATIVE")
        self.job_id = str(job_id)
        self.input_shape = shape
        self.input_length = 0 if raw is None else len(str(raw))
        super().__init__(f"STAGED_FILE_MISSING:{job_id} has no staged file "
                         f"(download_path_shape={shape}, length={self.input_length})")

    def to_dict(self) -> dict:
        return {"code": self.code, "acquisition_job_id": self.job_id,
                "download_path_shape": self.input_shape,
                "download_path_length": self.input_length}


class TargetLibraryError(RuntimeError):
    """The destination could not be used, for a named reason.

    PHASE L3.1 recorded the destination, so the only failures here were about the
    *identity* being unusable as an identity -- unknown, a path, or a role that never
    holds originals -- and about a destination that was already chosen, which must not
    be quietly replaced.  PHASE L3.2 acts on the destination, and this is still the
    failure it raises: an offline, read-only, unmounted, tampered or unknown Library
    stops the write with a code that says which condition stopped it.  What did not
    change is the other half of the contract -- **no substitution**.  The name is
    deliberately about the destination rather than the download, because a routing
    refusal happens before a provider is contacted, with nothing to clean up.
    """

    def __init__(self, code: str, detail: dict | None = None):
        super().__init__(code)
        self.code = code
        self.detail = detail or {}

    def to_dict(self) -> dict:
        return {"code": self.code, **self.detail}


class HandoffIntegrityError(RuntimeError):
    """The staged bytes are not what the record says -- refuse before anything commits.

    Owner L3.3-a §6/§14.  Subclasses :class:`RuntimeError` because that is the shape the
    route and the existing tests already catch, and is named so the caller learns *which*
    integrity check stopped it -- size or digest -- rather than one generic
    "verification failed".  Digests and lengths are published; paths are not.
    """

    def __init__(self, code: str, detail: dict | None = None):
        super().__init__(f"{code}:{json.dumps(detail or {}, sort_keys=True)[:400]}")
        self.code = code
        self.detail = detail or {}

    def to_dict(self) -> dict:
        return {"code": self.code, **self.detail}


def describe_destination_input(value: Any) -> dict:
    """What a caller *tried* to name as a destination, without repeating it.

    A refused destination is written into the event ledger, where it stays readable
    forever and is served back by ``GET /api/acquisition/jobs/{id}`` and ``/events``.
    Echoing the caller's string would therefore persist a machine path in the audit
    trail whenever someone pastes one instead of a library id, so the refusal names the
    shape and the length and keeps the location -- which is the rule ``path_policy``
    already applies to a refused *source* import.
    """
    raw = str(value or "")
    if not raw:
        shape = "EMPTY"
    elif re.match(r"^[A-Za-z]:[\\/]", raw):
        shape = "ABSOLUTE_PATH_WITH_DRIVE"
    elif raw.startswith("\\\\"):
        # a share is absolute too, and saying "with drive" about ``\\nas\archive`` would be a
        # wrong fact in the very record that exists to describe the rejected input accurately
        shape = "ABSOLUTE_PATH_UNC"
    elif raw.startswith(("/", "\\")):
        shape = "ABSOLUTE_PATH"
    elif "\\" in raw or "/" in raw:
        shape = "PATH_LIKE"
    else:
        shape = "PLAIN_IDENTIFIER"
    return {"input_shape": shape, "input_length": len(raw)}


def assert_acquisition_transition(current: AcquisitionState | str,
                                 target: AcquisitionState | str) -> None:
    current_state = current if isinstance(current, AcquisitionState) else AcquisitionState(current)
    target_state = target if isinstance(target, AcquisitionState) else AcquisitionState(target)
    if target_state not in ACQUISITION_TRANSITIONS[current_state]:
        raise AcquisitionFlowError(
            f"illegal acquisition transition: {current_state} -> {target_state}")


# --------------------------------------------------------------------------- #
# staging hand-off (the vault belongs to the orchestrator)
# --------------------------------------------------------------------------- #
def default_staging_root() -> Path:
    """Where downloaded bytes may be staged -- or a named refusal.

    PHASE L1: the old last resort was ``tempfile.gettempdir()/hcis/...``, i.e. a
    silent write onto the system drive whenever storage failed to resolve.  That
    turned "the operator has not chosen a library" into bytes in a place nobody
    told the product to use, and the vault handoff then ingested from there.
    Refusing is the contract; the caller can always pass an explicit staging root.
    """
    override = os.environ.get(STAGING_ENV)
    if override:
        return Path(override)
    try:
        from hcis.storage.runtime import get_runtime

        runtime = get_runtime()
        resolved = runtime.resolve()
        if resolved.ready:
            return Path(runtime.cache_path(DEFAULT_STAGING_SUBDIR))
    except Exception:
        pass
    raise DerivedDirUnresolvedError(
        "ACQUISITION_STAGING_UNRESOLVED: set " + STAGING_ENV + " or resolve a workspace; "
        "refusing to stage acquired bytes on the system drive")


def _relative_posix(base: Path, target: Path) -> str | None:
    """The location of ``target`` *inside* ``base``, as a relative POSIX path.

    A ledger row and an HTTP response must be able to say where bytes went without
    persisting a machine path -- an absolute path goes stale when the library is
    remounted, and it is exactly the value that must never become the destination's
    identity.  ``None`` means "not inside", which callers treat as a refusal, not as
    an empty string, so a stray absolute path cannot be laundered into a relative one.
    """
    try:
        return Path(target).resolve(strict=False).relative_to(Path(base).resolve(strict=False)
                                                              ).as_posix()
    except (ValueError, OSError):
        return None


def sha256_of_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stage_download_bytes(data: bytes, *, provider_id: str, external_id: str | None = None,
                        filename: str | None = None, staging_root: Path | str | None = None,
                        mime_type: str | None = None,
                        provenance: dict | None = None,
                        must_be_under: Path | str | None = None,
                        attribution: dict | None = None) -> dict:
    """Write fetched bytes to a staging path and return ``{path, sha256, size}``.

    This is the hand-off boundary: the acquisition engine owns *retrieval*,
    the Source Vault owns *immutability*. The staged file is content-addressed
    and verified after the write, so a torn download cannot reach the vault.

    PHASE L3.2 adds two things, both about not letting an unfinished or misplaced write
    look like a completed one:

    * ``must_be_under`` -- the resolved staging directory the caller was routed to.  A
      target outside it is refused *before anything is written*: the destination that
      was chosen is not allowed to be widened by whoever assembled the path next.
    * bytes land on ``<name>.part`` and are renamed only after the size and SHA-256 of
      what is on disk agree with what was fetched, so the final name never exists
      holding something that is not the whole object.

    ``attribution`` is written into the artifact directory as ``staging.json`` with
    relative paths only, which is what lets a later reader (or a restarted process)
    answer "which acquisition are these bytes from" without trusting a filename.
    """
    if data is None:
        raise ValueError("STAGE_REQUIRES_BYTES")
    root = Path(staging_root) if staging_root else default_staging_root()
    safe_provider = "".join(c for c in (provider_id or "provider") if c.isalnum() or c in "_-") or "provider"
    digest = hashlib.sha256(data).hexdigest()
    name = _safe_filename(filename or _guess_filename(external_id, mime_type) or f"{digest[:16]}.bin")
    target_dir = root / safe_provider / digest[:24]
    if must_be_under is not None:
        boundary = Path(must_be_under)
        if _relative_posix(boundary, target_dir) is None:
            raise RuntimeError(
                "STAGING_PATH_OUTSIDE_ROOT:the staged location is not inside the staging "
                "directory this acquisition was routed to; refusing to write")
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / name
    part = target_dir / (name + STAGING_PART_SUFFIX)
    with part.open("wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    written = part.stat().st_size
    actual = sha256_of_file(part)
    if actual != digest or written != len(data):
        # the unfinished bytes stay at the .part name, where they read as unfinished
        part.unlink(missing_ok=True)
        raise RuntimeError(f"STAGING_VERIFICATION_FAILED:sha256={actual}!={digest} "
                           f"or size={written}!={len(data)}")
    os.replace(part, target)
    sidecar = target.with_suffix(target.suffix + ".provenance.json")
    if provenance:
        sidecar.write_text(json.dumps({"sha256": digest, "size": written,
                                       # RC1-L33-8: relative, like staging.json.  Nothing reads
                                       # an absolute copy of this path, and a sidecar that
                                       # travels with the artifact must not carry the mount
                                       # point as one of its facts.
                                       "staged_relative_path": _relative_posix(root, target),
                                       "staged_at": datetime.now(timezone.utc).isoformat(),
                                       "provenance": provenance},
                                      ensure_ascii=False, indent=2), encoding="utf-8")
    if attribution:
        record = {"sha256": digest, "size": written, "state": "STAGED", "completed": True,
                  "staged_relative_path": _relative_posix(root, target),
                  "staged_at": datetime.now(timezone.utc).isoformat(),
                  **{k: v for k, v in attribution.items() if k != "staging_root"}}
        (target_dir / STAGING_OWNERSHIP_FILE).write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"path": str(target), "sha256": digest, "size": written,
            "provider_id": safe_provider, "mime_type": mime_type,
            "sidecar": str(sidecar) if provenance and sidecar.exists() else None,
            "staged_at": datetime.now(timezone.utc).isoformat()}


def _safe_filename(name: str) -> str:
    cleaned = re_sub_illegal(str(name or "download.bin")).strip() or "download.bin"
    return cleaned[:180]


def re_sub_illegal(name: str) -> str:
    import re

    return re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name).strip(". ")


def _guess_filename(external_id: str | None, mime_type: str | None) -> str | None:
    if not external_id:
        return None
    tail = str(external_id).rstrip("/").split("/")[-1]
    return tail if "." in tail else None


# --------------------------------------------------------------------------- #
# service
# --------------------------------------------------------------------------- #
class AcquisitionService:
    """DB-backed orchestration of connectors, rights, dedup and the queue."""

    def __init__(self, session, *, connectors: dict[str, Any] | None = None,
                 staging_root: Path | str | None = None,
                 privacy_class: str = PrivacyClass.LOCAL_PREFERRED.value):
        self.session = session
        self.connectors = connectors if connectors is not None else build_all()
        # Resolved lazily: constructing the service must stay possible (health and
        # search need no staging area), but any write attempt needs a real target.
        self._staging_root_explicit = Path(staging_root) if staging_root else None
        self.privacy_class = privacy_class
        self.events: list[dict] = []

    # --------------------------- helpers -------------------------------- #
    def _event(self, event_type: str, *, query_id: str | None = None,
               candidate_id: str | None = None, job_id: str | None = None,
               detail: dict | None = None) -> AcquisitionEvent:
        row = AcquisitionEvent(id=str(uuid.uuid4()), event_type=event_type, query_id=query_id,
                               candidate_id=candidate_id, job_id=job_id,
                               detail_json=detail or {})
        self.session.add(row)
        # The ledger is the only thing that can explain a failed run, so it is
        # committed where it is written. Deferring it to the end of the call
        # meant a mid-loop crash erased every trace of which institutions were
        # queried and what they returned (RC1-ACQ-A9-4).
        self.session.commit()
        self.events.append({"event_type": event_type, "detail": detail or {}})
        return row

    def _audit(self, event_type: str, *, object_ref: str | None, details: dict) -> AuditEvent:
        row = AuditEvent(id=str(uuid.uuid4()), event_type=event_type, actor="ACQUISITION_ENGINE",
                         object_ref=object_ref, details_json=details)
        self.session.add(row)
        return row

    def connector(self, provider_id: str):
        instance = self.connectors.get(provider_id)
        if instance is None:
            raise KeyError(f"no connector registered for provider '{provider_id}'")
        return instance

    def ensure_providers_synced(self) -> dict:
        return sync_to_db(self.session)

    # --------------------------- search --------------------------------- #
    async def run_search(self, query: str | QueryPlan, *, providers: Iterable[str] | None = None,
                        privacy_class: str | None = None, gap_ref: str | None = None,
                        intent: str = "INDEPENDENT", scope: dict | None = None,
                        limit: int = 10, store: bool = True) -> dict:
        """Plan → search → normalize → dedup → rights, per provider."""
        privacy = privacy_class or self.privacy_class
        plan = query if isinstance(query, QueryPlan) else plan_query(
            str(query), privacy_class=privacy, scope=scope or {}, intent=intent,
            source_gap_ref=gap_ref)
        assert_minimal_outbound(plan)
        provider_ids = list(providers) if providers else sorted(self.connectors)
        query_id = str(uuid.uuid4())
        if store:
            self.ensure_providers_synced()
            self.session.add(AcquisitionQuery(
                id=query_id, user_query=plan.original_query,
                expanded_queries_json=[e.to_dict() for e in plan.expanded_queries],
                language=plan.language, scope_json=plan.scope, source_gap_ref=plan.source_gap_ref,
                intent=plan.intent, privacy_json=plan.to_dict()["privacy_json"],
                generated_by=plan.generated_by))
            self.session.commit()
        self._event("QUERY_PLANNED", query_id=query_id, detail={
            "original": plan.original_query, "expanded_terms": plan.outbound_terms,
            "expansion_count": len(plan.expanded_queries), "privacy_class": privacy,
            "outbound_payload": {"terms": plan.outbound_terms, "has_source_text": False},
            "reason": plan.reason, "providers": provider_ids})

        engine = DedupEngine(self._existing_candidates(provider_ids))
        results: dict[str, dict] = {}
        candidates_stored = 0
        for provider_id in provider_ids:
            connector = self.connector(provider_id)
            started = datetime.now(timezone.utc)
            try:
                raw_candidates = await connector.search({"terms": plan.outbound_terms,
                                                        "q": plan.original_query, "limit": limit})
            except ProviderBlockedError as exc:
                results[provider_id] = {"status": JobStatus.BLOCKED_EXTERNAL.value,
                                        "health": ComponentHealth.BLOCKED_EXTERNAL.value,
                                        "blocked": exc.to_dict(), "candidates": 0}
                self._event("PROVIDER_BLOCKED", query_id=query_id, detail=exc.to_dict())
                continue
            except HttpPolicyError as exc:
                # One institution's robots/access verdict is that institution's
                # outcome. It used to escape the loop and turn the whole request
                # into a 500, which also threw away every other provider's result
                # and the entire event ledger.
                code = ("ROBOTS_DISALLOWED" if isinstance(exc, RobotsDisallowedError)
                        else "HTTP_POLICY_REFUSAL")
                detail = {"provider_id": provider_id, "code": code, **exc.to_dict()}
                results[provider_id] = {"status": JobStatus.BLOCKED_EXTERNAL.value,
                                        "health": ComponentHealth.BLOCKED_EXTERNAL.value,
                                        "refusal_code": code, "blocked": detail,
                                        "candidates": 0}
                self._event(code, query_id=query_id, detail=detail)
                continue
            except (httpx.HTTPError, AcquisitionFlowError, KeyError, ValueError,
                    SparqlError, SruError) as exc:
                results[provider_id] = {"status": JobStatus.FAILED.value,
                                        "error": f"{type(exc).__name__}: {exc}", "candidates": 0}
                self._event("SEARCH_FAILED", query_id=query_id,
                            detail={"provider_id": provider_id,
                                    "error": f"{type(exc).__name__}: {exc}"})
                continue
            stored: list[dict] = []
            for raw in raw_candidates:
                candidate = self._prepare_candidate(raw, plan=plan, provider_id=provider_id,
                                                   connector=connector, privacy=privacy)
                report = engine.evaluate(candidate)
                candidate["duplicate_status"] = report.final_outcome
                candidate["dedup"] = report.to_dict()
                decision = candidate["_decision"]
                candidate["acquisition_mode"] = decision_to_mode(
                    decision,
                    provider_default_mode=(getattr(connector.definition, "default_acquisition_mode", None)
                                           and connector.definition.default_acquisition_mode.value),
                    privacy_class=privacy).value
                if store:
                    self._store_candidate(candidate, decision, report, query_id)
                engine.index({**candidate, "candidate_id": candidate["candidate_id"]})
                stored.append({"candidate_id": candidate["candidate_id"],
                               "title": candidate.get("title"),
                               "rights_status": decision.rights_status,
                               "download_allowed": decision.download_allowed,
                               "acquisition_mode": candidate["acquisition_mode"],
                               "duplicate_status": report.final_outcome,
                               "media_url": candidate.get("media_url"),
                               "landing_url": candidate.get("landing_url")})
                candidates_stored += 1
            results[provider_id] = {
                "status": "OK" if stored else "NO_RESULTS",
                "candidates": len(stored),
                "search_meta": getattr(connector, "last_search_meta", {}),
                "trace": [t for t in getattr(connector, "trace", [])
                          if isinstance(t, dict)][-6:],
                "retrieved_at": started.isoformat(),
                "candidates_detail": stored,
            }
            self._event("SEARCH_COMPLETED", query_id=query_id, detail={
                "provider_id": provider_id, "returned": len(stored),
                "provider_reported_total": getattr(connector, "last_search_meta", {}).get("total_records")})
        summary = {"query_id": query_id, "plan": plan.to_dict(), "providers": results,
                   "candidates_stored": candidates_stored,
                   "blocked_external": [p for p, r in results.items()
                                        if r["status"] == JobStatus.BLOCKED_EXTERNAL.value],
                   "at": datetime.now(timezone.utc).isoformat(),
                   "build_versions": build_versions()}
        if store:
            self.session.commit()
        return summary

    def _prepare_candidate(self, raw: dict, *, plan: QueryPlan, provider_id: str,
                           connector, privacy: str) -> dict:
        candidate = dict(raw)
        candidate.setdefault("privacy_class", privacy)
        candidate["query_context"] = {"query_id": None, "original_query": plan.original_query,
                                      "outbound_terms": plan.outbound_terms,
                                      "intent": plan.intent, "language": plan.language}
        candidate["why_searched"] = (f"user/agent query '{plan.original_query}' expanded by "
                                     f"{plan.generated_by}; intent={plan.intent}")
        verdict = candidate.get("_robots_verdict")
        robots_allowed = candidate.get("_robots_allowed")
        decision = connector.evaluate_rights(candidate, raw_payload=candidate.get("raw"),
                                            robots_allowed=robots_allowed)
        candidate["_decision"] = decision
        candidate["rights_decision"] = decision_to_dict(decision)
        if verdict:
            candidate["_robots_verdict"] = verdict
        candidate.setdefault("external_id", candidate.get("identifier"))
        return candidate

    def _store_candidate(self, candidate: dict, decision: RightsDecision, report: DedupReport,
                         query_id: str | None) -> AcquisitionCandidate:
        row = self.session.get(AcquisitionCandidate, candidate["candidate_id"])
        metadata = {k: v for k, v in candidate.items()
                    if k not in ("_decision", "_robots_verdict") and k != "raw"}
        metadata["metadata_snapshot_keys"] = sorted((candidate.get("raw") or {}).keys())[:40]
        metadata["rights_signals"] = rights_signals(candidate, candidate.get("raw"))
        metadata["query_id"] = query_id
        payload = decision_to_dict(decision)
        payload["policy_checked_at"] = datetime.now(timezone.utc).isoformat()
        if row is None:
            row = AcquisitionCandidate(
                id=candidate["candidate_id"], provider_id=candidate["provider_id"],
                external_id=str(candidate.get("external_id") or "")[:512] or "(none)",
                persistent_identifier=persistent_identifier(candidate),
                title=str(candidate.get("title") or "(untitled)")[:2000] or "(untitled)",
                metadata_json=metadata, rights_json=payload,
                acquisition_mode=candidate.get("acquisition_mode") or AcquisitionMode.DISCOVERY_ONLY.value,
                relevance=candidate.get("relevance"))
            self.session.add(row)
        else:
            row.rights_json = payload
            row.acquisition_mode = candidate.get("acquisition_mode") or row.acquisition_mode
            row.metadata_json = metadata
        self._event("CANDIDATE_DISCOVERED", query_id=query_id,
                    candidate_id=row.id,
                    detail={"provider_id": row.provider_id, "title": row.title,
                            "rights_status": decision.rights_status,
                            "download_allowed": decision.download_allowed,
                            "acquisition_mode": row.acquisition_mode,
                            "duplicate_status": report.final_outcome})
        for decision_row in report.decisions:
            self.session.add(DedupDecision(
                id=str(uuid.uuid4()), candidate_id=row.id,
                matched_candidate_id=decision_row.matched_candidate_id,
                layer=decision_row.layer, outcome=decision_row.outcome,
                fingerprint=decision_row.fingerprint,
                evidence_json=decision_row.evidence))
        self._audit("ACQUISITION_RIGHTS_DECISION", object_ref=row.id,
                    details={"rights_status": decision.rights_status,
                            "download_allowed": decision.download_allowed,
                            "policy_source": decision.policy_source,
                            "reason": decision.reason, "mode": row.acquisition_mode})
        return row

    def _existing_candidates(self, provider_ids: Iterable[str]) -> list[dict]:
        rows = (self.session.query(AcquisitionCandidate)
                .filter(AcquisitionCandidate.provider_id.in_(list(provider_ids))).limit(500).all())
        out = []
        for row in rows:
            payload = dict(row.metadata_json or {})
            payload.update({"candidate_id": row.id, "provider_id": row.provider_id,
                            "external_id": row.external_id,
                            "persistent_identifier": row.persistent_identifier,
                            "title": row.title})
            out.append(payload)
        return out

    # --------------------------- rights -------------------------------- #
    def evaluate_rights(self, candidate_id: str, *, force_refresh: bool = False) -> dict:
        """Re-derive (or read back) the rights decision for a stored candidate."""
        row = self.session.get(AcquisitionCandidate, candidate_id)
        if row is None:
            raise KeyError(f"no candidate {candidate_id}")
        if not force_refresh:
            decision = dict_to_decision(row.rights_json)
            if decision is not None:
                return {"candidate_id": candidate_id, "rights_decision": decision_to_dict(decision),
                        "acquisition_mode": row.acquisition_mode, "source": "STORED"}
        connector = self.connector(row.provider_id)
        candidate = dict(row.metadata_json or {})
        candidate.update({"candidate_id": row.id, "provider_id": row.provider_id,
                          "external_id": row.external_id, "title": row.title,
                          "persistent_identifier": row.persistent_identifier})
        decision = connector.evaluate_rights(candidate, raw_payload=candidate)
        payload = decision_to_dict(decision)
        payload["policy_checked_at"] = datetime.now(timezone.utc).isoformat()
        mode = decision_to_mode(decision, provider_default_mode=(
            connector.definition.default_acquisition_mode.value if connector.definition else None),
            privacy_class=candidate.get("privacy_class") or self.privacy_class)
        row.rights_json = payload
        row.acquisition_mode = mode.value
        self.session.commit()
        self._event("RIGHTS_EVALUATED", candidate_id=row.id,
                    detail={"rights_status": decision.rights_status,
                            "download_allowed": decision.download_allowed, "mode": mode.value})
        return {"candidate_id": row.id, "rights_decision": payload,
                "acquisition_mode": mode.value, "source": "RECOMPUTED"}

    # --------------------------- queue --------------------------------- #
    def enqueue_download(self, candidate_id: str, *, created_by: str = "USER") -> dict:
        """Create a paired Job + AcquisitionJob in QUEUED_DOWNLOAD.

        Refuses anything that is not AUTO_DOWNLOAD, and says why — the refusal is
        the deliverable (gate A8: restricted results stay metadata + link).
        """
        row = self.session.get(AcquisitionCandidate, candidate_id)
        if row is None:
            raise KeyError(f"no candidate {candidate_id}")
        decision = dict_to_decision(row.rights_json)
        mode = row.acquisition_mode
        if decision is None:
            raise RightsRefusalError(
                f"NO_RIGHTS_DECISION:candidate {candidate_id} has no evaluated rights; "
                "evaluate rights before queueing (gate A2)", None,
                {"candidate_id": candidate_id})
        if mode != AcquisitionMode.AUTO_DOWNLOAD.value or not decision.download_allowed:
            blocked_state = (AcquisitionState.BLOCKED_AUTH
                             if decision.rights_status in AUTH_REQUIRED_STATUSES
                             else AcquisitionState.BLOCKED_RIGHTS)
            # walk the pair only as far as RIGHTS_CHECK, then let the refusal
            # itself be the transition — BLOCKED_RIGHTS -> BLOCKED_RIGHTS is not a
            # legal move and would hide which check refused.
            job_id = self._create_pair(candidate_id, [AcquisitionState.RIGHTS_CHECK])
            self._advance(job_id, blocked_state, detail={
                "reason": decision.reason, "rights_status": decision.rights_status,
                "mode": mode, "requested": "AUTO_DOWNLOAD"})
            self._audit("ACQUISITION_DOWNLOAD_REFUSED", object_ref=job_id,
                        details={"candidate_id": candidate_id, "mode": mode,
                                 "rights": decision_to_dict(decision), "created_by": created_by})
            if mode == AcquisitionMode.AUTO_DOWNLOAD.value:
                # the caller edited the mutable mode column, but the stored
                # decision still says NO: the decision wins, loudly.
                raise RightsRefusalError(
                    f"MODE_CONTRADICTS_DECISION:candidate {candidate_id} claims "
                    f"AUTO_DOWNLOAD while its recorded rights decision forbids it "
                    f"({decision.rights_status}: {decision.reason})",
                    decision, {"candidate_id": candidate_id, "job_id": job_id,
                               "mode": mode})
            return {"job_id": job_id, "status": blocked_state.value,
                    "acquisition_mode": mode, "refusal": decision.reason,
                    "rights_decision": decision_to_dict(decision),
                    "stored_as": "METADATA_AND_LINK" if mode == AcquisitionMode.METADATA_AND_LINK.value
                    else "DISCOVERY_ONLY"}
        job_id = self._create_pair(candidate_id,
                                   [AcquisitionState.RIGHTS_CHECK, AcquisitionState.QUEUED_DOWNLOAD])
        self._audit("ACQUISITION_DOWNLOAD_QUEUED", object_ref=job_id,
                    details={"candidate_id": candidate_id, "mode": mode,
                             "rights": decision_to_dict(decision), "created_by": created_by})
        return {"job_id": job_id, "status": AcquisitionState.QUEUED_DOWNLOAD.value,
                "candidate_id": candidate_id}

    def _create_pair(self, candidate_id: str, path: list[AcquisitionState]) -> str:
        """Create the paired ``Job`` + ``AcquisitionJob`` rows and walk them to the
        requested pipeline position, validating every step.

        The pair starts in CANDIDATE because that is where a discovered record
        legitimately is; skipping straight to QUEUED_DOWNLOAD would be the same
        kind of state-skipping the queue table exists to make visible.
        """
        job_id = str(uuid.uuid4())
        initial = AcquisitionState.CANDIDATE
        self.session.add(Job(id=job_id, job_type="SOURCE_ACQUISITION",
                             status=JobStatus.QUEUED.value,
                             payload_json={"candidate_id": candidate_id}))
        self.session.add(AcquisitionJob(id=job_id, candidate_id=candidate_id,
                                        state=initial.value))
        self.session.commit()
        current = initial
        job_row = self.session.get(AcquisitionJob, job_id)
        locked = self.session.get(Job, job_id)
        for target in path:
            assert_acquisition_transition(current, target)
            paired = STATE_TO_JOB_STATUS[target]
            if JobStatus(locked.status) is not paired:
                assert_transition(JobStatus(locked.status), paired)
                locked.status = paired.value
            job_row.state = target.value
            current = target
            self.session.commit()
            self._event("STATE_CHANGED", job_id=job_id, candidate_id=candidate_id,
                        detail={"to": target.value, "via": [s.value for s in path]})
        return job_id

    def _advance(self, job_id: str, target: AcquisitionState, *, detail: dict | None = None,
                 error: dict | None = None, finished: bool = False) -> AcquisitionJob:
        current = self.session.get(AcquisitionJob, job_id)
        if current is None:
            raise KeyError(f"no acquisition job {job_id}")
        assert_acquisition_transition(AcquisitionState(current.state), target)
        locked = self.session.get(Job, job_id)
        paired = STATE_TO_JOB_STATUS[target]
        if JobStatus(locked.status) is not paired:
            assert_transition(JobStatus(locked.status), paired)
            locked.status = paired.value
        current.state = target.value
        if error:
            current.error_json = error
        if finished:
            current.finished_at = datetime.now(timezone.utc)
        self.session.commit()
        self._event("STATE_CHANGED", job_id=job_id, candidate_id=current.candidate_id,
                    detail={"to": target.value, **(detail or {})})
        return current

    # ------------------- destination routing (PHASE L3.2) ----------------- #
    def _workspace_project_id(self) -> tuple[str, str]:
        """The workspace identity of *this session's own database*, plus where it came from.

        The registry keys its bindings to a project, and a destination only makes
        sense relative to the workspace whose rows are in front of us.  Asking
        ``get_runtime()`` would be asking a process-wide singleton about an environment
        variable: in a test run the session is a temporary workspace while the runtime
        points at whatever the process was launched with, and in the product the two
        could drift the same way.  ``hcis_meta.workspace_id`` is stamped into the
        database by the workspace manager -- the table's own docstring says identity
        there "cannot be faked by editing config" -- so it cannot disagree with the rows
        it is being asked about.  ``ACTIVE_PROJECT`` is never read here, and the source
        is returned so the caller can publish which authority answered.
        """
        from hcis.domain.models_ext import HcisMeta

        try:
            row = self.session.query(HcisMeta).filter(HcisMeta.key == "workspace_id").first()
        except SQLAlchemyError:
            return "", "ABSENT"
        if row is None or not str(row.value or ""):
            return "", "ABSENT"
        return str(row.value), "DATABASE_META"

    @staticmethod
    def _library_owning(registry, path: Path):
        """Which registered Library owns a resolved write target, decided by ancestry.

        Resolution is not finished until that answer is exactly one library.  None
        means the bytes would land somewhere nobody authorised; more than one means a
        nested mount made the choice ambiguous.  Both are refusals, because the whole
        point of an identity-based destination is that every write can be attributed
        to a ``library_id`` afterwards.
        """
        from hcis.storage.path_policy import norm

        target = norm(path)
        holders = [lib for lib in registry.list()
                   if target == norm(Path(str(lib.root_path)))
                   or str(target).startswith(str(norm(Path(str(lib.root_path)))) +
                                            os.sep)]
        return holders

    def resolve_staging_destination(self, job_id: str, *, record: bool = True) -> dict:
        """Where the bytes for this job may land -- or a named refusal, before any I/O.

        PHASE L3.2 consumes the destination PHASE L3.1 persisted, and only that.  The
        order is fixed and it happens *before* the provider is contacted: load the job,
        read ``target_library_id`` -- a NULL there is a refusal, not an invitation to
        pick a convenient library -- resolve that identity through the production
        registry resolver (:meth:`hcis.storage.libraries.LibraryRegistry.resolve_for_write`),
        verify the marker agrees with the registry row, check the role may hold
        originals, check the status accepts writes, then -- and only then -- get a
        staging path, which must be attributable to exactly one Library.

        Nothing here chooses a *different* library.  An offline, read-only, unmounted,
        tampered or unknown destination is an error the operator sees by name; the
        recorded selection is left exactly as it was, because clearing it would destroy
        the fact that makes the retry correct.  Nor is the destination ever rebuilt
        from a path, an environment variable, the working directory, HOME, TEMP,
        registration order or a process-global active project -- those are the inputs
        this phase exists to stop trusting.

        ``record`` writes the ledger rows; the read-only projection passes False.
        """
        from hcis.domain.models_ext import ORIGINAL_LIBRARY_ROLES
        from hcis.storage.libraries import LibraryError, LibraryRegistry

        job = self.session.get(AcquisitionJob, job_id)
        if job is None:
            raise KeyError(f"no acquisition job {job_id}")
        candidate_row = self.session.get(AcquisitionCandidate, job.candidate_id)
        registry = LibraryRegistry(self.session)
        target = job.target_library_id
        project, project_source = self._workspace_project_id()
        refused = None
        try:
            if not target:
                # OWNER CORRECTION (L3.2): an unpersisted destination is not a choice
                # this operation is allowed to make.  Selecting a SOURCE or PRIMARY at
                # execution time would put the decision in the process rather than in
                # the record, and the record is the thing L3.1 was built to create.
                # Default selection, if it is wanted at all, is a separate pre-I/O
                # operation that persists the id, commits it and writes
                # TARGET_LIBRARY_ASSIGNED -- and only then may a provider be contacted.
                raise LibraryError("LIBRARY_TARGET_UNRESOLVED:acquisition_jobs."
                                   "target_library_id is NULL: no destination has been "
                                   "recorded for this job")
            staging = registry.resolve_for_write(
                project, kind="source", explicit=str(target),
                subdir=STAGING_SUBDIR, permitted_roles=ORIGINAL_LIBRARY_ROLES,
                create=False)
            selected_by = "PERSISTED_TARGET_LIBRARY"
        except LibraryError as exc:
            refused = str(exc)
        if refused is not None:
            resolver_code = refused.split(":", 1)[0]
            library = registry.get(str(target)) if target else None
            detail = {"acquisition_job_id": job_id,
                      "candidate_id": job.candidate_id,
                      "provider_id": (candidate_row.provider_id if candidate_row else None),
                      "requested_target_library_id": target,
                      "resolver_code": resolver_code,
                      "domain_code": destination_domain_code(resolver_code,
                                                             None if library is None
                                                             else library.status),
                      "reason": refused,
                      "effect": "NOTHING_WRITTEN: no provider contacted, no staging "
                                "directory created, the recorded destination is unchanged"}
            if library is not None:
                detail.update({"library_status": library.status,
                               "library_role": library.library_type,
                               "recorded_target_library_id_unchanged":
                                   job.target_library_id})
            if record:
                self._event("TARGET_LIBRARY_REFUSED", job_id=job_id,
                            candidate_id=job.candidate_id,
                            detail={"code": detail["domain_code"], **detail})
            raise TargetLibraryError(detail["domain_code"], detail)

        holders = self._library_owning(registry, staging)
        if len(holders) != 1:
            # RC1-L33-1 applies here too: this dict is published as a 409 body *and* written into
            # the event ledger, so the absolute resolved path has to stay inside the process.  The
            # caller still learns the shape and length of what could not be attributed.
            shape = describe_destination_input(staging)
            detail = {"acquisition_job_id": job_id,
                      "staging_shape": shape["input_shape"],
                      "staging_length": shape["input_length"],
                      "libraries_owning_the_target": [lib.library_id for lib in holders],
                      "reason": "the resolved staging target is not attributable to exactly "
                                "one registered Library"
                                + (" (no library root contains it)" if not holders
                                   else " (nested library roots made the choice ambiguous)"),
                      "code": "STAGING_UNATTRIBUTED"}
            if record:
                self._event("TARGET_LIBRARY_REFUSED", job_id=job_id,
                            candidate_id=job.candidate_id, detail=detail)
            raise TargetLibraryError("STAGING_UNATTRIBUTED", detail)
        library = holders[0]
        # every check that can refuse has now passed -- role, writability, mount,
        # identity, and attribution to exactly one Library -- so, and only so, the
        # destination gains its staging namespace
        Path(staging).mkdir(parents=True, exist_ok=True)

        from hcis.storage.workspace import free_bytes

        root = Path(str(library.root_path))
        measured = free_bytes(root)
        route = {
            "acquisition_job_id": job_id,
            "candidate_id": job.candidate_id,
            "provider_id": candidate_row.provider_id if candidate_row else None,
            "target_library_id": library.library_id,
            "target_selected_by": selected_by,
            "library_role": library.library_type,
            "library_status": library.status,
            "read_only": bool(library.read_only),
            "staging_dir": str(staging),
            "staging_relative_path": _relative_posix(root, staging),
            "capacity": {"root_free_bytes": measured,
                         "capacity_determinable": measured is not None},
            "identity_verified": True,
            # which authority answered "which workspace is this" -- DATABASE_META is
            # the only acceptable value in the product; publishing it is what makes
            # "the destination was never reconstructed from env/cwd/HOME/process global"
            # a readable fact rather than a promise
            "project_identity_source": project_source,
            "effect": "ROUTED: the persisted destination is the write target; no "
                      "substitution was performed",
        }
        if record:
            self._event("TARGET_LIBRARY_RESOLVED", job_id=job_id,
                        candidate_id=job.candidate_id,
                        detail={k: route[k] for k in ("acquisition_job_id", "provider_id",
                                                     "target_library_id", "target_selected_by",
                                                     "library_role", "library_status",
                                                     "identity_verified")})
            self._event("STAGING_RESOLVED", job_id=job_id, candidate_id=job.candidate_id,
                        detail={"acquisition_job_id": job_id,
                                "target_library_id": library.library_id,
                                "staging_relative_path": route["staging_relative_path"],
                                "capacity": route["capacity"]})
        return route

    def staging_report(self, job_id: str) -> dict:
        """What the staging area says about this job right now, read from disk.

        The ownership record lives *inside* the artifact directory (``staging.json``),
        not only in the directory name, so a partial artifact can still be attributed
        after a crash -- which is the question §8 asks: which acquisition do these
        unfinished bytes belong to, and are they finished?
        """
        job = self.session.get(AcquisitionJob, job_id)
        if job is None:
            raise KeyError(f"no acquisition job {job_id}")
        report = {"acquisition_job_id": job_id, "target_library_id": job.target_library_id,
                  "state": job.state, "recorded_download_path": bool(job.download_path),
                  "staging": None, "partial_artifacts": [], "ownership_record": None}
        try:
            route = self.resolve_staging_destination(job_id, record=False)
        except (TargetLibraryError, KeyError) as exc:
            report["routing_refusal"] = (exc.to_dict() if isinstance(exc, TargetLibraryError)
                                         else {"code": "JOB_NOT_FOUND"})
            return report
        job_dir = Path(route["staging_dir"]) / job_id
        report["staging"] = {"staging_relative_path": route["staging_relative_path"],
                             "exists": job_dir.is_dir()}
        if not job_dir.is_dir():
            return report
        owner = job_dir / STAGING_OWNERSHIP_FILE
        if owner.is_file():
            try:
                report["ownership_record"] = json.loads(owner.read_text(encoding="utf-8"))
            except ValueError as exc:
                report["ownership_record"] = {"corrupt": f"{type(exc).__name__}: {exc}"}
        for part in sorted(job_dir.rglob("*" + STAGING_PART_SUFFIX)):
            report["partial_artifacts"].append({
                "relative_path": _relative_posix(job_dir, part),
                "bytes": part.stat().st_size,
                "completed": False})
        return report

    async def execute_queued_download(self, job_id: str) -> dict:
        """Run the download a queued job already describes -- including a retry.

        PHASE L3.2 needs this as a product entry point for two reasons that are really
        one: the destination is recorded *after* a candidate is queued (so executing has
        to be addressable by job), and a retry must re-run *the same job*, because a
        retry that created a second job would also be free to choose a second
        destination.  A failed job goes back through QUEUED_DOWNLOAD rather than
        jumping straight to DOWNLOADING -- the state machine is the record of what was
        attempted, and ``FAILED -> QUEUED_DOWNLOAD`` is the transition that says
        "someone asked for another attempt" without pretending the first one did not
        happen.  Nothing here picks a library: the persisted destination is read again
        by :meth:`resolve_staging_destination`, which is the only place that decides.
        """
        job = self.session.get(AcquisitionJob, job_id)
        if job is None:
            raise KeyError(f"no acquisition job {job_id}")
        state = AcquisitionState(job.state)
        if state is AcquisitionState.FAILED:
            job.retry_count = int(job.retry_count or 0) + 1
            job.error_json = {}
            job.finished_at = None
            self.session.commit()
            # The locked job-state machine allows ``FAILED -> QUEUED`` and nothing else,
            # so the paired row is walked back through the queue rather than jumping to
            # RUNNING -- the transition table is the record of "this was attempted
            # before", and bypassing it would be the same lie as a skipped stage.
            locked = self.session.get(Job, job_id)
            if locked is not None and JobStatus(locked.status) is JobStatus.FAILED:
                assert_transition(JobStatus.FAILED, JobStatus.QUEUED)
                locked.status = JobStatus.QUEUED.value
                self.session.commit()
            self._advance(job_id, AcquisitionState.QUEUED_DOWNLOAD,
                          detail={"retry_count": job.retry_count,
                                  "target_library_id": job.target_library_id,
                                  "reason": "RETRY_SAME_DESTINATION: a retry re-attempts the "
                                            "recorded destination; it does not re-choose one"})
        elif state is not AcquisitionState.QUEUED_DOWNLOAD:
            detail = {"acquisition_job_id": job_id, "state": job.state,
                      "reason": "only a job that is queued for download, or failed and being "
                                "retried, can be executed by this operation"}
            self._event("TARGET_LIBRARY_REFUSED", job_id=job_id, candidate_id=job.candidate_id,
                        detail={"code": "NOT_A_QUEUED_DOWNLOAD", **detail})
            raise AcquisitionFlowError(f"NOT_A_QUEUED_DOWNLOAD:{job_id}:{job.state}")
        return await self.perform_download(job_id)

    async def perform_download(self, job_id: str) -> dict:
        """Execute a queued download into staging, with the rights gate re-checked.

        PHASE L3.2 added one step in front of everything: the recorded destination is
        resolved and validated first, so a job pointed at an offline, read-only,
        unmounted or tampered Library refuses *without contacting the provider* --
        bytes that were already fetched would put the operator in the position the
        decision forbids, of having to decide where unfinished data goes.  Staged bytes
        land inside the resolved Library's own staging namespace, under the job id, and
        every artifact carries an ownership record naming the job, candidate, provider
        and destination by identity rather than by directory name.
        """
        job = self.session.get(AcquisitionJob, job_id)
        if job is None:
            raise KeyError(f"no acquisition job {job_id}")
        candidate_row = self.session.get(AcquisitionCandidate, job.candidate_id)
        connector = self.connector(candidate_row.provider_id)
        candidate = dict(candidate_row.metadata_json or {})
        candidate.update({"candidate_id": candidate_row.id,
                          "provider_id": candidate_row.provider_id,
                          "external_id": candidate_row.external_id,
                          "title": candidate_row.title,
                          "persistent_identifier": candidate_row.persistent_identifier,
                          "candidate_row_rights": candidate_row.rights_json})
        # A2 re-check against the STORED decision, before any network call.
        stored_decision = dict_to_decision(candidate_row.rights_json)
        try:
            assert_download_permitted(stored_decision, candidate=candidate,
                                      provider=connector.definition.to_dict()
                                      if connector.definition else None)
        except RightsRefusalError as exc:
            self._advance(job_id, AcquisitionState.BLOCKED_RIGHTS, error=exc.to_dict(),
                          finished=True)
            raise
        candidate["rights_decision"] = decision_to_dict(stored_decision)

        # ---- L3.2: destination, identity, capacity -- all before any provider I/O ----
        route = self.resolve_staging_destination(job_id)
        job_dir = Path(route["staging_dir"]) / job_id
        expected = candidate.get("file_size") or job.expected_size
        measured = route["capacity"]["root_free_bytes"]
        if expected and route["capacity"]["capacity_determinable"] and measured is not None \
                and int(measured) < int(expected):
            detail = {"acquisition_job_id": job_id,
                      "target_library_id": route["target_library_id"],
                      "reason": "the destination volume is measurably too small for the "
                                "object this job would fetch",
                      "root_free_bytes": int(measured), "expected_bytes": int(expected),
                      "effect": "NOTHING_WRITTEN and NO OTHER LIBRARY CONSIDERED: a full "
                                "destination is reported, not routed around"}
            self._event("TARGET_LIBRARY_REFUSED", job_id=job_id,
                        candidate_id=job.candidate_id,
                        detail={"code": "TARGET_CAPACITY_INSUFFICIENT", **detail})
            raise TargetLibraryError("TARGET_CAPACITY_INSUFFICIENT", detail)

        leftovers = sorted(p for p in job_dir.rglob("*" + STAGING_PART_SUFFIX)) if job_dir.is_dir() else []
        if leftovers:
            self._event("STAGING_PARTIAL_PRESENT", job_id=job_id,
                        candidate_id=job.candidate_id,
                        detail={"acquisition_job_id": job_id,
                                "target_library_id": route["target_library_id"],
                                "partial_relative_paths": [_relative_posix(job_dir, p)
                                                           for p in leftovers],
                                "partial_bytes": [p.stat().st_size for p in leftovers],
                                "resumable": False,
                                "reason": "an earlier attempt left unfinished bytes; they are "
                                          "not a completed acquisition and this build does not "
                                          "claim to resume them"})

        self._advance(job_id, AcquisitionState.DOWNLOADING)
        filename = _safe_filename(
            os.path.basename(str(candidate.get("media_url") or "").split("?")[0])
            or f"{candidate_row.id}.bin")
        raw_target = str(job_dir / "raw" / candidate_row.provider_id / filename)
        ownership = {"acquisition_job_id": job_id, "candidate_id": candidate_row.id,
                     "provider_id": candidate_row.provider_id,
                     "external_id": candidate_row.external_id,
                     "target_library_id": route["target_library_id"],
                     "target_selected_by": route["target_selected_by"],
                     # identity plus a locator relative to the Library: this record
                     # travels with the bytes and outlives the mount, so an
                     # absolute path here would be the one thing a later reader
                     # must not have to trust
                     "staging_relative_root": _relative_posix(
                         Path(route["staging_dir"]), job_dir),
                     "state": "DOWNLOADING",
                     "completed": False,
                     # this build buffers the media response and writes once, so there is
                     # no resume protocol to claim; saying so is part of the artifact's
                     # contract, and a test reads it back
                     "resumable": False}
        job_dir.mkdir(parents=True, exist_ok=True)
        (job_dir / STAGING_OWNERSHIP_FILE).write_text(
            json.dumps(ownership, ensure_ascii=False, indent=2), encoding="utf-8")
        self._event("DOWNLOAD_STARTED", job_id=job_id, candidate_id=job.candidate_id,
                    detail={"acquisition_job_id": job_id, "provider_id": candidate_row.provider_id,
                            "target_library_id": route["target_library_id"],
                            "staging_relative_path": _relative_posix(
                                Path(route["staging_dir"]), job_dir) + "/" + filename,
                            "capacity": route["capacity"]})
        try:
            outcome = await connector.download(candidate, raw_target)
        except RightsRefusalError as exc:
            self._advance(job_id, AcquisitionState.BLOCKED_RIGHTS, error=exc.to_dict(),
                          finished=True)
            raise
        except ProviderBlockedError as exc:
            self._advance(job_id, AcquisitionState.FAILED,
                          error={"blocked": exc.to_dict()}, finished=True)
            raise
        except OSError as exc:
            # a failed write is reported against the destination that was chosen; the
            # destination is never changed as a side effect of the write failing
            code = ("TARGET_CAPACITY_EXCEEDED" if getattr(exc, "errno", None) == errno.ENOSPC
                    else "STAGING_WRITE_FAILED")
            self._advance(job_id, AcquisitionState.FAILED,
                          error={"code": code, "target_library_id": route["target_library_id"],
                                 "error": f"{type(exc).__name__}: {exc}"}, finished=True)
            self._event("DOWNLOAD_FAILED", job_id=job_id, candidate_id=job.candidate_id,
                        detail={"acquisition_job_id": job_id, "code": code,
                                "target_library_id": route["target_library_id"],
                                "rerouted": False,
                                "error": f"{type(exc).__name__}: {exc}"})
            raise
        except (httpx.HTTPError, ValueError) as exc:
            self._advance(job_id, AcquisitionState.FAILED,
                          error={"error": f"{type(exc).__name__}: {exc}"}, finished=True)
            self._event("DOWNLOAD_FAILED", job_id=job_id, candidate_id=job.candidate_id,
                        detail={"acquisition_job_id": job_id, "code": "PROVIDER_FETCH_FAILED",
                                "target_library_id": route["target_library_id"],
                                "partial_relative_paths": [
                                    _relative_posix(job_dir, p)
                                    for p in sorted(job_dir.rglob("*" + STAGING_PART_SUFFIX))]
                                if job_dir.is_dir() else [],
                                "error": f"{type(exc).__name__}: {exc}"})
            raise
        except Exception as exc:
            # Anything the named branches do not cover still has to close the state.  The
            # rate limiter's own exhaustion error did exactly that when this list named
            # three families and the transport raised a fourth: the route answered 502,
            # the ledger left the job in DOWNLOADING forever, and a later reader could not
            # tell an interrupted attempt from one still running.
            self._advance(job_id, AcquisitionState.FAILED,
                          error={"code": "PROVIDER_FETCH_FAILED",
                                 "target_library_id": route["target_library_id"],
                                 "error": f"{type(exc).__name__}: {exc}"}, finished=True)
            self._event("DOWNLOAD_FAILED", job_id=job_id, candidate_id=job.candidate_id,
                        detail={"acquisition_job_id": job_id, "code": "PROVIDER_FETCH_FAILED",
                                "target_library_id": route["target_library_id"],
                                "rerouted": False,
                                "error": f"{type(exc).__name__}: {exc}"})
            raise
        data = Path(outcome["path"]).read_bytes()
        try:
            staged = stage_download_bytes(data, provider_id=candidate_row.provider_id,
                                         external_id=candidate_row.external_id,
                                         filename=filename,
                                         staging_root=job_dir / "staged",
                                         must_be_under=job_dir,
                                         mime_type=outcome.get("mime_type"),
                                         provenance=outcome.get("provenance"),
                                         attribution=ownership)
        except RuntimeError as exc:
            # two ways the staged write can refuse itself, and neither may leave the job
            # sitting in DOWNLOADING: bytes that landed outside the routed directory, and
            # bytes that are not what the buffer claimed to be.  The second one is the
            # silent-corruption case -- the file is the size expected but hashes
            # differently -- and it is only knowable from the disk, so it has to be
            # *reported* rather than promoted to a final name.
            code = ("STAGING_PATH_OUTSIDE_ROOT"
                    if str(exc).startswith("STAGING_PATH_OUTSIDE_ROOT")
                    else "STAGING_VERIFICATION_FAILED")
            self._advance(job_id, AcquisitionState.FAILED,
                          error={"code": code, "target_library_id": route["target_library_id"],
                                 "error": str(exc)}, finished=True)
            self._event("DOWNLOAD_FAILED", job_id=job_id, candidate_id=job.candidate_id,
                        detail={"acquisition_job_id": job_id, "code": code,
                                "target_library_id": route["target_library_id"],
                                "rerouted": False, "reason": str(exc)})
            raise
        except OSError as exc:
            # the bytes were fetched but could not be promoted inside the destination --
            # the destination is still the answer, and the failure needs a name
            code = ("TARGET_CAPACITY_EXCEEDED" if getattr(exc, "errno", None) == errno.ENOSPC
                    else "STAGING_WRITE_FAILED")
            self._advance(job_id, AcquisitionState.FAILED,
                          error={"code": code, "target_library_id": route["target_library_id"],
                                 "error": f"{type(exc).__name__}: {exc}"}, finished=True)
            self._event("DOWNLOAD_FAILED", job_id=job_id, candidate_id=job.candidate_id,
                        detail={"acquisition_job_id": job_id, "code": code,
                                "target_library_id": route["target_library_id"],
                                "rerouted": False,
                                "error": f"{type(exc).__name__}: {exc}"})
            raise
        # RC1-L33-8 (Owner L3.3-a.1): the connector's raw object path is deliberately *not*
        # published.  It used to travel as ``raw_download_path`` with no reader anywhere -- one
        # write, zero reads -- and its only effect was to put the operator's staging directory
        # into an HTTP response body.  What a caller needs is which Library, which relative path,
        # the digest and the byte count; the absolute location stays in this process and in
        # ``AcquisitionJob.download_path``.
        staged["target_library_id"] = route["target_library_id"]
        staged["staging_relative_path"] = _relative_posix(Path(route["staging_dir"]),
                                                          Path(staged["path"]))
        # the job's own ownership record is what a restarted process reads first, so it
        # has to say "complete" when the bytes are complete -- the per-directory record
        # written by ``stage_download_bytes`` is a copy that travels with the artifact
        (job_dir / STAGING_OWNERSHIP_FILE).write_text(
            json.dumps(dict(ownership, state="STAGED", completed=True, resumable=False,
                            sha256=staged["sha256"], bytes=staged["size"],
                            staged_relative_path=staged["staging_relative_path"],
                            staged_at=datetime.now(timezone.utc).isoformat()),
                           ensure_ascii=False, indent=2), encoding="utf-8")
        if staged["sha256"] != outcome["sha256"]:
            self._advance(job_id, AcquisitionState.FAILED,
                          error={"reason": "STAGED_HASH_MISMATCH",
                                 "expected": outcome["sha256"], "actual": staged["sha256"]},
                          finished=True)
            raise RuntimeError("STAGED_HASH_MISMATCH")
        job.checksum = staged["sha256"]
        job.download_path = staged["path"]
        job.bytes_downloaded = staged["size"]
        job.expected_size = candidate.get("file_size") or staged["size"]
        job.rights_decision_json = decision_to_dict(stored_decision)
        self.session.commit()
        self._event("DOWNLOAD_COMPLETED", job_id=job_id, candidate_id=job.candidate_id,
                    detail={"acquisition_job_id": job_id, "provider_id": candidate_row.provider_id,
                            "target_library_id": route["target_library_id"],
                            "sha256": staged["sha256"], "bytes": staged["size"],
                            "staging_relative_path": staged["staging_relative_path"],
                            "completed": True})
        self._advance(job_id, AcquisitionState.IMPORTING,
                      detail={"sha256": staged["sha256"], "bytes": staged["size"],
                              "staging_relative_path": staged["staging_relative_path"],
                              "target_library_id": route["target_library_id"]})
        return {"job_id": job_id, "staged": staged, "provenance": outcome["provenance"],
                "robots": outcome.get("robots"), "state": AcquisitionState.IMPORTING.value,
                "destination": {k: route[k] for k in ("target_library_id", "target_selected_by",
                                                      "library_role", "library_status",
                                                      "staging_relative_path")},
                "capacity": route["capacity"],
                "retrieval_channel": outcome["provenance"].get("retrieval_channel")}

    # --------------------------- destination (L3.1: record only) -------- #
    def assign_target_library(self, job_id: str, *, target_library_id: str,
                              selected_by: str = "USER") -> dict:
        """Record which Library this acquisition is meant for.  Writes no bytes.

        PHASE L3.1 is persistence only: the value lands on
        ``AcquisitionJob.target_library_id`` and nothing else happens -- no
        staging move, no vault re-target, no state transition, no provider or
        rights behaviour.  ``import_to_vault_handoff`` still decides its own
        destination from its argument, and making it *read* this column is L3.2.

        Identity, not location: the column holds a ``libraries.library_id``, so
        remounting the library on another drive -- or setting it offline -- leaves
        the selection intact and recoverable.  A path in this column would make the
        job depend on a drive letter, which is the failure this phase exists to end.

        Fail-closed on a second opinion: once a destination is chosen, changing it
        is a *reroute*, and no reroute operation exists yet.  Refusing is the only
        honest behaviour available, and the attempt is written to the ledger so a
        later reader can see that someone asked.
        """
        job = self.session.get(AcquisitionJob, job_id)
        if job is None:
            raise KeyError(f"no acquisition job {job_id}")
        from hcis.domain.models_ext import ORIGINAL_LIBRARY_ROLES
        from hcis.storage.libraries import LibraryRegistry

        library = LibraryRegistry(self.session).get(str(target_library_id or ""))
        if library is None:
            detail = {"reason": "no such library in the registry -- a destination is a "
                                "``library_id``, never a filesystem path; the refused value "
                                "is described rather than repeated so a pasted path cannot "
                                "become a permanent entry in the audit trail",
                      "registry_rows_considered": len(LibraryRegistry(self.session).list()),
                      **describe_destination_input(target_library_id)}
            self._event("TARGET_LIBRARY_REFUSED", job_id=job_id,
                        candidate_id=job.candidate_id,
                        detail={"code": "TARGET_LIBRARY_UNKNOWN", **detail})
            raise TargetLibraryError("TARGET_LIBRARY_UNKNOWN", detail)
        if library.library_type not in ORIGINAL_LIBRARY_ROLES:
            detail = {"target_library_id": library.library_id,
                      "library_type": library.library_type,
                      "allowed": list(ORIGINAL_LIBRARY_ROLES),
                      "reason": "a destination for acquired originals must be able to "
                                "hold originals"}
            self._event("TARGET_LIBRARY_REFUSED", job_id=job_id, candidate_id=job.candidate_id,
                        detail={"code": "TARGET_LIBRARY_ROLE_INVALID", **detail})
            raise TargetLibraryError("TARGET_LIBRARY_ROLE_INVALID", detail)
        if job.target_library_id == library.library_id:
            # idempotent: same answer twice is one fact, not two ledger entries
            return {"job_id": job_id, "target_library_id": job.target_library_id,
                    "changed": False, "idempotent": True, "selected_by": selected_by,
                    "library": {"library_id": library.library_id, "name": library.name,
                                "library_type": library.library_type,
                                "status": library.status, "read_only": bool(library.read_only)}}
        if job.target_library_id:
            detail = {"job_id": job_id, "current_target_library_id": job.target_library_id,
                      "requested_target_library_id": library.library_id,
                      "reason": "this acquisition already has a recorded destination; "
                                "changing it is a reroute, which L3.1 does not offer"}
            self._event("TARGET_LIBRARY_REFUSED", job_id=job_id, candidate_id=job.candidate_id,
                        detail={"code": "TARGET_LIBRARY_ALREADY_SELECTED", **detail})
            raise TargetLibraryError("TARGET_LIBRARY_ALREADY_SELECTED", detail)
        job.target_library_id = library.library_id
        self.session.commit()
        # No availability test here on purpose: a library that is temporarily OFFLINE
        # can still be the *intended* destination, and clearing or refusing the record
        # because the drive is not mounted right now would lose the fact we are
        # preserving.  L3.2 decides what to do at execution time.
        self._event("TARGET_LIBRARY_ASSIGNED", job_id=job_id, candidate_id=job.candidate_id,
                    detail={"target_library_id": library.library_id,
                            "library_type": library.library_type,
                            "status_at_selection": library.status,
                            "read_only_at_selection": bool(library.read_only),
                            "selected_by": selected_by,
                            "acquisition_state": job.state,
                            "effect": "PERSISTED_ONLY: no bytes moved, no state changed"})
        return {"job_id": job_id, "target_library_id": library.library_id,
                "changed": True, "idempotent": False, "selected_by": selected_by,
                "acquisition_state": job.state,
                "library": {"library_id": library.library_id, "name": library.name,
                            "library_type": library.library_type, "status": library.status,
                            "read_only": bool(library.read_only)}}

    def target_library_of(self, job_id: str) -> dict:
        """What the ledger of this job's destination looks like, read back from the DB."""
        job = self.session.get(AcquisitionJob, job_id)
        if job is None:
            raise KeyError(f"no acquisition job {job_id}")
        from hcis.storage.libraries import LibraryRegistry

        library = LibraryRegistry(self.session).get(job.target_library_id or "")
        events = [e for e in self.session.query(AcquisitionEvent).filter_by(
            job_id=job_id).order_by(AcquisitionEvent.created_at).all()
            if e.event_type in ("TARGET_LIBRARY_ASSIGNED", "TARGET_LIBRARY_REFUSED")]
        return {"job_id": job_id, "target_library_id": job.target_library_id,
                "selected": job.target_library_id is not None,
                "registry_row_present": library is not None,
                # identity fields only: a destination read-back must not be a way to
                # ask the server where its drives are mounted
                "library": None if library is None else {
                    "library_id": library.library_id, "name": library.name,
                    "library_type": library.library_type, "status": library.status,
                    "read_only": bool(library.read_only)},
                "selection_events": [{"type": e.event_type, "at": (e.created_at.isoformat()
                                                                   if e.created_at else None),
                                      "detail": e.detail_json} for e in events]}

    # --------------------------- vault hand-off ------------------------- #
    def import_to_vault_handoff(self, job_id: str, *, vault_root: Path | str | None = None,
                               ingest: bool = True,
                               target_library_id: str | None = None) -> dict:
        """Hand the staged file to the orchestrator's Source Vault.

        The vault code is *called*, never copied: the immutable copy, the
        content-addressed layout and the SHA-256 uniqueness stay in
        :class:`hcis.services.source_vault.SourceVaultService`.

        PHASE L2 seam only, no routing policy: when the caller names a
        ``target_library_id`` the destination becomes that library's root -- and a
        read-only or missing library is a named refusal rather than a silent
        substitution, because "write it somewhere else instead" is exactly how a
        user ends up with bytes on a drive nobody chose.  When no library is named,
        the destination is unchanged from before this phase (explicit root, else the
        resolved workspace vault).  Choosing *which* library an acquisition should
        land in is L3 and is deliberately not decided here.
        """
        job = self.session.get(AcquisitionJob, job_id)
        if job is None:
            raise JobNotFoundError(job_id)
        candidate = self.session.get(AcquisitionCandidate, job.candidate_id)
        decision = dict_to_decision(job.rights_decision_json or candidate.rights_json)
        path = Path(job.download_path or "")
        staged_recovery = None
        if not job.download_path or not path.is_file():
            # PHASE L3.3-b §12: a Library root is a property of the registry, not of the
            # record.  L3.2 routes acquisition staging *inside* the destination Library, so
            # moving that root moves the staged bytes with it and leaves the recorded absolute
            # path pointing at where the directory used to be.  Refusing there would make the
            # recovery the Owner asks for impossible, so the artifact is resolved the way the
            # rest of L3.3 resolves everything -- recorded library id plus the relative path
            # the download wrote -- and the Acquisition row is *not* rewritten to match.
            relocated = self._relocate_staged_artifact(job)
            if relocated is None:
                # ``Path("")`` resolves to the current directory, which *does* exist -- so a
                # job that never staged anything used to reach the hash step and die with
                # PermissionError on ``.``.  The honest answer is a named refusal before any
                # file is opened: there are no bytes here to hand off.  RC1-L33-1: the refusal
                # reports the *shape* of the recorded path, never the path itself.
                raise StagedFileMissing(job_id, job.download_path)
            path, staged_recovery = relocated
        actual_size = path.stat().st_size
        verified = sha256_of_file(path)
        # ---- §6: byte identity is measured, never taken from a name, a URL or a sidecar
        expected_size = job.expected_size
        integrity = {"sha256_measured": verified, "size_measured": actual_size,
                     "provider_checksum_present": bool(job.checksum),
                     "expected_size_present": expected_size is not None}
        if expected_size is not None and int(expected_size) != actual_size:
            raise HandoffIntegrityError(
                "STAGED_SIZE_MISMATCH",
                dict(integrity, expected_size=int(expected_size), which="expected_size"))
        if job.bytes_downloaded is not None and int(job.bytes_downloaded) != actual_size:
            raise HandoffIntegrityError(
                "STAGED_SIZE_MISMATCH",
                dict(integrity, expected_size=int(job.bytes_downloaded),
                     which="bytes_downloaded"))
        if job.checksum and verified != str(job.checksum).lower():
            raise HandoffIntegrityError(
                "STAGED_HASH_MISMATCH",
                dict(integrity, expected_sha256=str(job.checksum).lower()))
        # a provider that supplied no checksum is not a refusal: the digest measured here
        # *becomes* the authoritative ContentBlob identity
        integrity["authoritative_sha256"] = verified
        if staged_recovery is not None:
            # which copy was actually handed over, and how it was found: the recorded absolute
            # path was stale, the library-relative identity was not.
            integrity["staged_recovery"] = staged_recovery
        try:
            staging_relative = str(path.relative_to(self.staging_root))
        except (ValueError, OSError):
            staging_relative = path.name
        handoff = {
            # RC1-L33-1: this dict is published -- into every ``VAULT_HANDOFF_REFUSED``
            # event detail and into the HTTP body -- so it carries the staging location
            # *relative to the resolved Library*, never an absolute root.
            "staging_relative_path": staging_relative,
            "sha256": verified,
            "size": job.bytes_downloaded or path.stat().st_size,
            "candidate_id": candidate.id, "provider_id": candidate.provider_id,
            "external_id": candidate.external_id,
            "persistent_identifier": candidate.persistent_identifier,
            "title": candidate.title,
            "rights_decision": decision_to_dict(decision) if decision else {},
            "provenance": (candidate.metadata_json or {}).get("provenance"),
            "job_id": job_id,
        }
        if not ingest:
            return {"status": "HANDOFF_PREPARED", "handoff": handoff}
        try:
            from hcis.services.source_vault import SourceVaultService
        except ImportError as exc:  # vault not present in this deployment
            self._event("VAULT_HANDOFF_DEFERRED", job_id=job_id, detail={
                "reason": f"SOURCE_VAULT_UNAVAILABLE:{type(exc).__name__}", "handoff": handoff})
            return {"status": "HANDOFF_PREPARED", "handoff": handoff,
                    "reason": "SOURCE_VAULT_UNAVAILABLE"}
        # ---- PHASE L3.3-a: the record is the only destination authority ----------------
        # Owner §1/§2/§3/§4/§14.  Nothing here chooses a Library: ``target_library_id`` is
        # read from the job, a missing value refuses instead of bootstrapping from the body,
        # a body that disagrees is a conflict rather than a redirect, and ``vault_root`` is
        # compared against the registered root of the recorded Library and never used as a
        # destination.  The §4 checks themselves live in exactly one place
        # (:meth:`hcis.storage.libraries.LibraryRegistry.resolve_for_write` -> 
        # ``_writable_library_root``), so this cannot grow a second opinion about the order.
        # Every refusal is raised as a named :class:`TargetLibraryError`, which is how
        # §14 gets one HTTP semantics for one class of domain answer.
        from hcis.domain.models_ext import ORIGINAL_LIBRARY_ROLES
        from hcis.storage.libraries import LibraryError, LibraryRegistry

        persisted = job.target_library_id
        requested = str(target_library_id) if target_library_id else None

        def refuse(code: str, detail: dict):
            payload = {"code": code, "acquisition_job_id": job_id,
                       "candidate_id": job.candidate_id, **detail}
            self._event("VAULT_HANDOFF_REFUSED", job_id=job_id, candidate_id=job.candidate_id,
                        detail=payload)
            self._audit("ACQUISITION_HANDOFF_REFUSED", object_ref=job_id,
                        details={"code": code, "target_library_id": persisted,
                                 "sha256": verified})
            self.session.commit()
            raise TargetLibraryError(code, detail)

        if persisted and requested and requested != persisted:
            refuse("TARGET_LIBRARY_CONFLICT", {
                "persisted_target_library_id": persisted,
                "requested_target_library_id": requested,
                "reason": "the request named a different destination than the one recorded on "
                          "the job; neither is preferred silently and the recorded value is "
                          "not overwritten -- and a matching vault_root does not vote on it",
                "effect": "NOTHING_WRITTEN"})
        if not persisted:
            # §16 F: a body-named target may not bootstrap an assignment.  That is the L3.1
            # operation, which persists the id and writes its own ledger event first.
            refuse("TARGET_LIBRARY_UNRESOLVED", {
                "reason": "this job has no recorded destination, so no Library is authorised "
                          "to receive this import",
                "target_named_by_caller": bool(requested),
                "vault_root_named_by_caller": bool(vault_root),
                "assignment_is_a_separate_operation": "POST /jobs/{id}/target",
                "effect": "NOTHING_WRITTEN"})

        registry = LibraryRegistry(self.session)
        row = registry.get(str(persisted))
        if vault_root:
            shape = describe_destination_input(vault_root)
            named = Path(str(vault_root)).resolve(strict=False)
            registered = (Path(str(row.root_path)).resolve(strict=False)
                          if row is not None else None)
            if registered is None or named != registered:
                # §3, and RC1-L33-1 holds here: the raw absolute value is never published --
                # the caller is told the shape and the length of what was rejected.
                refuse("VAULT_ROOT_TARGET_CONFLICT", {
                    "target_library_id": persisted,
                    "target_registered": row is not None,
                    "vault_root_shape": shape["input_shape"],
                    "vault_root_length": shape["input_length"],
                    "reason": "the vault root named in the request is not the registered root "
                              "of the Library recorded on this job; naming a path cannot "
                              "re-point a recorded destination",
                    "effect": "NOTHING_WRITTEN"})

        project, project_source = self._workspace_project_id()
        try:
            root = registry.resolve_for_write(
                project, kind="source", explicit=str(persisted), subdir="",
                permitted_roles=ORIGINAL_LIBRARY_ROLES, create=False)
        except LibraryError as exc:
            resolver_code = str(exc).split(":", 1)[0]
            refuse(destination_domain_code(resolver_code,
                                           None if row is None else row.status), {
                "target_library_id": persisted,
                "resolver_code": resolver_code,
                "registry_status": None if row is None else row.status,
                "library_role": None if row is None else row.library_type,
                "reason": str(exc),
                "recorded_target_library_id_unchanged": job.target_library_id,
                "effect": "NOTHING_WRITTEN"})
        # the vault layout is content-addressed *beneath* this root, so the root has to be
        # the recorded Library's own -- a nested library root would otherwise let an
        # ancestor claim the bytes (see §5's subdir contract test for the collision side)
        holders = self._library_owning(registry, root)
        # "most specific" only decides anything when it is *unique*.  Two Library rows may name the
        # same root (nothing in ``update_root`` stops that, and the registry's own row ordering
        # decides which one ``max`` returns on a tie), so this guard used to attribute -- or refuse
        # -- depending on which row happened to sort first, while its sibling one hop earlier
        # (``resolve_staging_destination``) refuses the identical registry state outright.  Bytes
        # must never be committed under a destination that a second Library also claims, so a tie
        # is now a refusal regardless of order, and a genuinely nested pair still resolves to the
        # deeper root as before.
        widest = max((len(str(lib.root_path)) for lib in holders), default=None)
        tied = [lib for lib in holders if len(str(lib.root_path)) == widest]
        most_specific = tied[0] if len(tied) == 1 else None
        if most_specific is None or most_specific.library_id != persisted:
            refuse("VAULT_ROOT_UNATTRIBUTED", {
                "target_library_id": persisted,
                "libraries_owning_the_root": [lib.library_id for lib in holders],
                "ambiguous_claimants_of_the_most_specific_root": [lib.library_id for lib in tied],
                "reason": "the resolved Source Vault root is not attributable to the recorded "
                          "Library as its single most specific owner",
                "effect": "NOTHING_WRITTEN"})
        destination = {"selected_by": "PERSISTED_TARGET_LIBRARY",
                       "destination_authority": "PERSISTED_TARGET_LIBRARY",
                       "library_id": persisted,
                       "library_role": most_specific.library_type,
                       "registry_status": most_specific.status,
                       "identity_verified": True,
                       "project_identity_source": project_source,
                       # RC1-L33-1: the absolute root stays inside the process; the durable
                       # answer is library id + relative path, which survives a remount.
                       "root_recorded_as": "LIBRARY_ID_PLUS_RELATIVE_PATH"}
        root = Path(root)
        # ---- PHASE L3.3-b §1/§8: a call on an already-committed handoff replays it -------
        # Owner B5: "READY was committed but the caller never received HTTP success."  The
        # job is the record of the commit, so a second call must answer with the identities
        # the first one minted and mint nothing else -- no second Source, version, blob,
        # location, byte copy, ``VAULT_IMPORTED`` or audit envelope.  It is not a shortcut
        # either: ``commit_readiness`` re-measures the claim below, so replaying a READY job
        # whose final bytes have since gone missing is a refusal, not an echo.
        if job.state == AcquisitionState.READY.value and job.imported_source_version_id:
            return self._replay_committed_handoff(job, handoff=handoff, verified=verified,
                                                 actual_size=actual_size,
                                                 persisted=str(persisted),
                                                 destination=destination)
        provenance = dict(handoff["provenance"] or {
            "provider": candidate.provider_id,
            "institutional_collection": (candidate.metadata_json or {}).get("institutional_collection"),
            "source_url": (candidate.metadata_json or {}).get("landing_url"),
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
            "sha256": verified, "rights": decision_to_dict(decision) if decision else {}})
        # the connector's own provenance is authoritative, but the catalogue
        # fields the candidate carries are part of the citation too: fill what is
        # missing, never overwrite what the download recorded.
        candidate_meta = dict(candidate.metadata_json or {})
        for key, value in (("institutional_collection", candidate_meta.get("institutional_collection")),
                           ("collection", candidate_meta.get("collection")),
                           ("source_url", candidate_meta.get("landing_url")),
                           ("external_id", candidate.external_id),
                           ("persistent_identifier", candidate.persistent_identifier),
                           ("provider", candidate.provider_id), ("sha256", verified)):
            if value is not None and provenance.get(key) in (None, ""):
                provenance[key] = value
        annotation = {
            "acquisition": {"job_id": job_id, "candidate_id": candidate.id,
                            "provider_id": candidate.provider_id,
                            "external_id": candidate.external_id,
                            "persistent_identifier": candidate.persistent_identifier,
                            "retrieval_method": (candidate.metadata_json or {}).get("retrieval_method"),
                            "retrieval_protocol": (candidate.metadata_json or {}).get("retrieval_protocol")},
            "provenance": provenance,
            "rights_decision": handoff["rights_decision"],
            "acquisition_mode": AcquisitionMode.AUTO_DOWNLOAD.value,
            "ingested_via": "hcis.acquisition.service.import_to_vault_handoff",
            # which destination was used, and *why* it was that one -- so a record
            # never silently depends on a drive nobody named
            "destination": destination,
        }
        vault = SourceVaultService(self.session, root)
        from hcis.services.source_vault import VaultImmutableError

        try:
            ingested = vault.ingest(path, local_only=False, title=candidate.title,
                                    provenance=provenance,
                                    # PHASE L3.3-b §4-§7: if this job's own earlier attempt got as
                                    # far as committing a version before it died, that version *is*
                                    # this acquisition's identity -- the vault is asked to finish it,
                                    # not to mint a competing one.
                                    reuse_version_id=self._committed_version_id(
                                        job, digest=verified, staged_path=path),
                                    # RC1-L33-5: `path` is the staging artifact.  The vault
                                    # would otherwise record it as a second PhysicalLocation
                                    # for the same digest inside this very Library, giving a
                                    # transient working copy the same standing as the original
                                    # and leaving a stale pointer behind when staging is cleaned.
                                    register_incoming_location=False)
        except VaultImmutableError as exc:
            # §9: the vault refused because *different* bytes already live at this digest's
            # canonical name.  That is a named domain refusal, not a server fault -- the same
            # class of defect as RC1-STO-8 -- and the vault's own message carries an absolute
            # path, so it is not published (RC1-L33-1).
            self._event("VAULT_HANDOFF_REFUSED", job_id=job_id, candidate_id=candidate.id,
                        detail={"code": "VAULT_ORIGINAL_IMMUTABLE",
                                "target_library_id": persisted,
                                "sha256_measured": verified,
                                "content_addressed_directory": f"{verified[:2]}/{verified}",
                                "artifact_name": path.name,
                                "error_type": type(exc).__name__,
                                "reason": "the recorded Library already holds different bytes "
                                          "under this digest; an original is never overwritten "
                                          "and the incoming bytes are refused",
                                "effect": "NOTHING_WRITTEN"})
            self._audit("ACQUISITION_HANDOFF_REFUSED", object_ref=job_id,
                        details={"code": "VAULT_ORIGINAL_IMMUTABLE",
                                 "target_library_id": persisted, "sha256": verified})
            self.session.commit()
            raise HandoffIntegrityError("VAULT_ORIGINAL_IMMUTABLE", {
                "target_library_id": persisted, "sha256_measured": verified,
                "artifact_name": path.name, "error_type": type(exc).__name__,
                "effect": "NOTHING_WRITTEN"}) from None
        if ingested.get("reused_source_version_id"):
            # §9: the ledger has to be able to tell "this handoff ran once" from "this
            # handoff ran again after an interrupted attempt and found its own work".  The
            # boundary that was crossed is not recorded here -- a process that died cannot
            # write its own crash event -- but what the residue *was* is, and the retry that
            # converged is attributable to the version it reused rather than to a new one.
            self._event("VAULT_HANDOFF_RECOVERED", job_id=job_id, candidate_id=candidate.id,
                        detail={"source_version_id": ingested["source_version_id"],
                                "source_id": ingested["source_id"],
                                "target_library_id": persisted, "sha256": verified,
                                "residual_state": "SOURCE_VERSION_COMMITTED, BYTE IDENTITY "
                                                  "ESTABLISHED ON THIS ATTEMPT",
                                "duplicate_version_created": False,
                                "second_source_created": False,
                                "recovery_attempt": True})
        version_id = ingested["source_version_id"]
        source_id = ingested["source_id"]
        # the bytes are already final here: this only adds acquisition provenance
        vault.annotate_ingest_metadata(version_id, annotation)
        job.imported_source_version_id = version_id
        self.session.commit()

        # PHASE L3.3-b B4: every identity row the handoff owns is now durable -- Source,
        # SourceVersion, ContentBlob, PhysicalLocation, and the job's pointer at the version
        # -- and the AcquisitionJob is still in IMPORTING.  Recovery from here must not
        # recreate any of them: it resolves the final bytes through version -> blob ->
        # location -> Library Registry, and only the READY transition is still missing.
        crash_boundaries.hit("B4", site="acquisition.import_to_vault_handoff:"
                                        "identities-committed-before-READY")

        # ---- §11: nothing reaches READY on the strength of having written something ----
        from hcis.storage.vault_registry import VaultRegistry

        readiness = self.commit_readiness(
            version_id=version_id, expected_sha256=verified, expected_size=actual_size,
            target_library_id=persisted, staged_path=path,
            registry=VaultRegistry(self.session))
        if not readiness["ready"]:
            self._event("VAULT_HANDOFF_NOT_READY", job_id=job_id, candidate_id=candidate.id,
                        detail={"code": "VAULT_COMMIT_NOT_READY",
                                "source_version_id": version_id, "source_id": source_id,
                                "target_library_id": persisted,
                                "reasons": readiness["reasons"],
                                "evidence": readiness["evidence"],
                                "state_after": self.session.get(AcquisitionJob, job_id).state,
                                "effect": "READY_WITHHELD: the committed rows stay auditable"})
            self.session.commit()
            raise HandoffIntegrityError("VAULT_COMMIT_NOT_READY", {
                "source_version_id": version_id, "target_library_id": persisted,
                "reasons": readiness["reasons"], "effect": "READY_WITHHELD"})
        # §9's order, and the reason it was wrong before: ``_event`` commits where it writes,
        # so emitting ``VAULT_COMMIT_READY`` here put a *success* envelope in the ledger one
        # commit before READY existed. A process killed in that window left "committed"
        # recorded against a job still in IMPORTING, and the retry -- taking the converge path,
        # because READY is what distinguishes a replay -- emitted the envelope a second time.
        # READY is committed first now, and the gap between it and the envelopes has a named
        # boundary, so the claim is reached by running the product instead of argued about.
        self._advance(job_id, AcquisitionState.READY, detail={"source_version_id": version_id},
                      finished=True)
        crash_boundaries.hit("B4b", site="acquisition.import_to_vault_handoff:"
                                         "READY-committed-before-the-success-envelope")
        self._event("VAULT_COMMIT_READY", job_id=job_id, candidate_id=candidate.id,
                    detail={"source_version_id": version_id, "blob_id": readiness["evidence"].get(
                        "blob_id"), "location_id": readiness["evidence"].get("location_id"),
                        "library_id": persisted,
                        "final_sha256": readiness["evidence"].get("final_sha256"),
                        "final_size": readiness["evidence"].get("final_size"),
                        "resolved_via": readiness["evidence"].get("resolved_via")})
        self._event("VAULT_IMPORTED", job_id=job_id, candidate_id=candidate.id,
                    detail={"source_version_id": version_id, "sha256": verified,
                            "source_id": source_id, "destination": destination})
        self._audit("ACQUISITION_VAULT_IMPORT", object_ref=version_id,
                    details={"job_id": job_id, "sha256": verified,
                             "provider": candidate.provider_id,
                             "rights": handoff["rights_decision"],
                             "destination": destination,
                             "fingerprint_of_provenance": sha256_of(handoff["provenance"] or {})})
        self.session.commit()
        # PHASE L3.3-b B5: the commit is durable -- READY, the state change, ``VAULT_IMPORTED``
        # and the audit envelope are all in the database now -- and this is the last line
        # before the caller can be handed an answer.  Armed, the process dies right here, so
        # the retry in §8 has to recognise a handoff that already happened rather than
        # perform it again.
        crash_boundaries.hit("B5", site="acquisition.import_to_vault_handoff:"
                                        "READY-committed-before-the-response")
        return {"status": "IMPORTED", "handoff": handoff, "source_version_id": version_id,
                "source_id": source_id, "sha256": verified,
                "deduplicated": ingested.get("deduplicated", False),
                # which library received the bytes, and why that one
                "destination": destination, "blob": ingested.get("blob"),
                "byte_identity": integrity, "readiness": readiness,
                "recovered_from_interrupted_attempt": bool(
                    ingested.get("reused_source_version_id")),
                "idempotent_replay": False,
                "acquisition_state": AcquisitionState.READY.value}

    def _relocate_staged_artifact(self, job) -> tuple[Path, dict] | None:
        """Find the staged copy by identity when the recorded absolute path has gone stale.

        Returns ``(path, evidence)`` or ``None`` -- never a guess that is dressed up as a
        finding.  The two durable anchors are the job's recorded ``target_library_id`` and the
        ``staging_relative_path`` the download wrote into its own completion event, which is
        relative to that Library's root.  The containment test is not decoration: a relative
        path that resolves outside the Library (a hand-edited ledger, a mount that swapped)
        must not become a licence to read anywhere on the machine.
        """
        from sqlalchemy import select

        from hcis.storage.libraries import LibraryRegistry

        library_id = str(job.target_library_id or "")
        if not library_id:
            return None
        rows = self.session.scalars(select(AcquisitionEvent)
                                    .where(AcquisitionEvent.job_id == job.id)
                                    .order_by(AcquisitionEvent.created_at,
                                              AcquisitionEvent.id)).all()
        relative = None
        for row in reversed(rows):
            if row.event_type != "DOWNLOAD_COMPLETED":
                continue
            candidate = str((row.detail_json or {}).get("staging_relative_path") or "")
            if candidate:
                relative = candidate
                break
        if not relative:
            return None
        library = LibraryRegistry(self.session).get(library_id)
        if library is None:
            return None
        root = Path(str(library.root_path))
        # the recorded path is relative to the Library's *staging namespace*, which is itself
        # inside the Library root; both spellings are tried because a remount is exactly the
        # moment when a single guess stops being good enough, and two hits is a refusal rather
        # than a coin toss.
        candidates = [root / STAGING_SUBDIR / relative, root / relative]
        located = [candidate for candidate in candidates
                   if _relative_posix(root, candidate) is not None and candidate.is_file()]
        if len(located) != 1:
            return None
        return located[0], {
            "recovered_via": "TARGET_LIBRARY_ID_PLUS_RECORDED_RELATIVE_PATH",
            "target_library_id": library_id,
            "staging_relative_path": _relative_posix(root, located[0]),
            "recorded_absolute_path_used": False,
            "acquisition_row_rewritten": False,
        }

    def _committed_version_id(self, job, *, digest: str, staged_path: Path) -> str | None:
        """The version this job's *own* interrupted attempt already committed, if any.

        PHASE L3.3-b §4-§7 make a retry converge on the identities the crashed attempt minted
        instead of growing new ones, and that needs an attribution which is not "same digest,
        same library" -- that would adopt a different acquisition of the same bytes, and under
        L2.1 byte identity is not bibliographic identity: two documents whose bytes happen to
        match are two Sources.  The attribution used here is the one the vault already writes
        for every ingest: the version's ``metadata_json.original_path`` names the artifact this
        job staged, and that artifact lives in a directory named by this job's own id.

        Two matches are a defect, not a choice, so the method refuses rather than picking.

        The job's own ``imported_source_version_id`` is consulted **first**: it is the one
        attribution the product wrote deliberately rather than inferred, and a boundary between
        its commit and the READY transition (B4) is exactly where the heuristic would otherwise
        be asked to do work it cannot guarantee.  A pointer that names a row which is not this
        digest is a contradiction in the record and is refused, not worked around.
        """
        from sqlalchemy import select

        digest = str(digest).lower()
        pointer = str(job.imported_source_version_id or "")
        if pointer:
            pointed = self.session.get(SourceVersion, pointer)
            if pointed is None:
                raise HandoffIntegrityError("RECOVERY_POINTER_ROW_MISSING", {
                    "acquisition_job_id": str(job.id), "source_version_id": pointer,
                    "sha256": digest,
                    "reason": "the job points at a version row that does not exist; the record "
                              "is reported, not reconstructed",
                    "effect": "NOTHING_WRITTEN"})
            if str(pointed.sha256).lower() != digest:
                raise HandoffIntegrityError("RECOVERY_POINTER_DIGEST_MISMATCH", {
                    "acquisition_job_id": str(job.id), "source_version_id": pointer,
                    "pointer_sha256": str(pointed.sha256), "measured_sha256": digest,
                    "reason": "the recorded version and the bytes in front of us disagree, so "
                              "neither can be said to be this handoff",
                    "effect": "NOTHING_WRITTEN"})
            return str(pointed.id)

        rows = self.session.scalars(select(SourceVersion)
                                    .where(SourceVersion.sha256 == digest)).all()
        matches = []
        for row in rows:
            recorded = str((row.metadata_json or {}).get("original_path") or "")
            if not recorded or Path(recorded).name != Path(staged_path).name:
                continue
            if str(recorded) == str(staged_path):
                matches.append(row.id)
                continue
            # a staging *root* that moved between the crash and the retry still names this job
            parts = {part.lower() for part in Path(recorded.replace("\\", "/")).parts}
            if str(job.id).lower() in parts:
                matches.append(row.id)
        if len(matches) > 1:
            raise HandoffIntegrityError("RECOVERY_VERSION_AMBIGUOUS", {
                "acquisition_job_id": str(job.id), "sha256": str(digest),
                "candidate_version_ids": sorted(matches),
                "reason": "more than one committed version is attributable to this job's staged "
                          "artifact, and a recovery that picks one silently is a second import "
                          "wearing the first one's name",
                "effect": "NOTHING_WRITTEN"})
        return matches[0] if matches else None

    def _replay_committed_handoff(self, job, *, handoff: dict, verified: str, actual_size: int,
                                  persisted: str, destination: dict) -> dict:
        """PHASE L3.3-b §1/§8 (boundary B5): answer a second call from the first one's commit.

        Nothing is created and nothing is re-annotated -- no second Source, SourceVersion,
        ContentBlob, PhysicalLocation, byte copy, ``VAULT_IMPORTED`` or audit envelope, and no
        state transition out of a terminal READY.  It is not a cached echo either:
        :meth:`commit_readiness` re-measures every clause the READY job claims, so replaying a
        record whose final bytes have gone missing or no longer hash right is refused by name,
        which is exactly what Owner §11's cases B and C require of a record that has drifted.
        """
        from hcis.storage.vault_registry import VaultRegistry

        version_id = str(job.imported_source_version_id)
        version = self.session.get(SourceVersion, version_id)
        if version is None:
            # READY names a version that is not in the table.  Replaying that as a success
            # would be the loudest possible lie, and rewriting the pointer would be a repair
            # nobody authorised.
            raise HandoffIntegrityError("READY_SOURCE_VERSION_MISSING", {
                "acquisition_job_id": str(job.id), "source_version_id": version_id,
                "target_library_id": persisted,
                "reason": "the job claims READY at a version row that does not exist; the "
                          "record is reported, not reconstructed",
                "effect": "NOTHING_WRITTEN"})
        registry = VaultRegistry(self.session)
        readiness = self.commit_readiness(
            version_id=version_id,
            expected_sha256=verified,
            expected_size=actual_size,
            target_library_id=persisted,
            staged_path=Path(str(job.download_path or "")),
            registry=registry)
        if not readiness["ready"]:
            self._event("VAULT_HANDOFF_NOT_READY", job_id=str(job.id),
                        candidate_id=job.candidate_id,
                        detail={"code": "VAULT_COMMIT_NOT_READY",
                                "replay_of_a_ready_job": True,
                                "source_version_id": version_id, "source_id": version.source_id,
                                "target_library_id": persisted,
                                "reasons": readiness["reasons"],
                                "state_after": str(job.state),
                                "effect": "READY_CLAIM_NOT_REEARNED: nothing was rewritten"})
            self.session.commit()
            raise HandoffIntegrityError("VAULT_COMMIT_NOT_READY", {
                "source_version_id": version_id, "target_library_id": persisted,
                "reasons": readiness["reasons"], "effect": "READY_CLAIM_NOT_REEARNED",
                "replay_of_a_ready_job": True})
        blob = registry.blob_for_sha(verified)
        if blob is not None:
            blob["locations"] = registry.locations_for(blob["blob_id"])
        from sqlalchemy import func, select

        envelopes = {event: int(self.session.scalar(
            select(func.count(AcquisitionEvent.id))
            .where(AcquisitionEvent.job_id == str(job.id),
                   AcquisitionEvent.event_type == event)) or 0)
            for event in ("VAULT_COMMIT_READY", "VAULT_IMPORTED")}
        audit_present = int(self.session.scalar(
            select(func.count(AuditEvent.id))
            .where(AuditEvent.event_type == "ACQUISITION_VAULT_IMPORT",
                   AuditEvent.object_ref == version_id)) or 0)
        # Boundary B4b is the window where READY is durable and the envelopes describing that
        # commit are not.  They are written here -- once, and only where absent -- because the
        # statement they carry is *true* of a commit that did happen, and §9 asks the ledger to
        # reconstruct the final ids.  The presence check above is what keeps this from being a
        # second semantic commit: a replay of a fully-recorded handoff writes nothing at all.
        wrote_on_replay = []
        if envelopes["VAULT_COMMIT_READY"] == 0:
            self._event("VAULT_COMMIT_READY", job_id=str(job.id), candidate_id=job.candidate_id,
                        detail={"source_version_id": version_id,
                                "blob_id": readiness["evidence"].get("blob_id"),
                                "location_id": readiness["evidence"].get("location_id"),
                                "library_id": persisted,
                                "final_sha256": readiness["evidence"].get("final_sha256"),
                                "final_size": readiness["evidence"].get("final_size"),
                                "resolved_via": readiness["evidence"].get("resolved_via"),
                                "written_on_replay": True})
            wrote_on_replay.append("VAULT_COMMIT_READY")
        if envelopes["VAULT_IMPORTED"] == 0:
            self._event("VAULT_IMPORTED", job_id=str(job.id), candidate_id=job.candidate_id,
                        detail={"source_version_id": version_id, "sha256": verified,
                                "source_id": version.source_id, "destination": destination,
                                "written_on_replay": True})
            wrote_on_replay.append("VAULT_IMPORTED")
        if audit_present == 0:
            self._audit("ACQUISITION_VAULT_IMPORT", object_ref=version_id,
                        details={"job_id": str(job.id), "sha256": verified,
                                 "provider": handoff.get("provider_id"),
                                 "rights": handoff.get("rights_decision") or {},
                                 "destination": destination,
                                 "fingerprint_of_provenance": sha256_of(
                                     handoff.get("provenance") or {}),
                                 "written_on_replay": True})
            wrote_on_replay.append("ACQUISITION_VAULT_IMPORT")
        self._event("VAULT_HANDOFF_REPLAY", job_id=str(job.id), candidate_id=job.candidate_id,
                    detail={"source_version_id": version_id, "source_id": version.source_id,
                            "blob_id": readiness["evidence"].get("blob_id"),
                            "location_id": readiness["evidence"].get("location_id"),
                            "library_id": persisted,
                            "final_sha256": readiness["evidence"].get("final_sha256"),
                            "final_size": readiness["evidence"].get("final_size"),
                            "resolved_via": readiness["evidence"].get("resolved_via"),
                            "second_semantic_commit": False,
                            "duplicate_identities_created": False,
                            "state_transition": "NONE (READY is terminal)",
                            # §9 has to be able to reconstruct the commit stage the first
                            # attempt reached: this names which envelopes were already there
                            # when the replay arrived and which the replay had to complete.
                            "semantic_envelopes_already_written": envelopes,
                            "audit_envelope_already_written": bool(audit_present),
                            "written_by_this_replay": wrote_on_replay})
        self.session.commit()
        return {"status": "IMPORTED", "handoff": handoff, "source_version_id": version_id,
                "source_id": version.source_id, "sha256": verified, "deduplicated": True,
                "destination": destination, "blob": blob,
                "byte_identity": {"sha256_measured": verified, "size_measured": actual_size,
                                  "authoritative_sha256": readiness["evidence"].get(
                                      "final_sha256"),
                                  "authoritative_size": readiness["evidence"].get("final_size"),
                                  "replayed_from": "COMMITTED_STATE"},
                "readiness": readiness, "idempotent_replay": True,
                "recovered_from_interrupted_attempt": False,
                "acquisition_state": str(job.state)}

    def commit_readiness(self, *, version_id: str, expected_sha256: str, expected_size: int,
                         target_library_id: str, staged_path: Path, registry) -> dict:
        """Owner §11: what READY claims, each part measured through the registry.

        The staged file is deliberately not consulted for authority -- only to know what the
        digest *was* and to prove the final bytes are not that same file.  A row existing in
        the database is not readiness either: a version whose bytes cannot be resolved
        through ContentBlob -> PhysicalLocation -> Library Registry is reported NOT READY,
        with every failed clause named, so the incomplete state is auditable rather than
        hidden behind a green state transition.

        §8's case B needs one distinction kept straight.  The bytes are the blob's, and the
        registry may answer a read from *any* reachable copy of them -- that is the whole
        point of byte identity.  Readiness is about the destination the operator recorded,
        so the copy that gets re-measured here is the one the target Library's own
        ``PhysicalLocation`` row points at, and a global pick that happens to land on an
        identical copy in a second Library is reported as context, not as a failure.
        """
        from hcis.domain.models_ext import ContentBlob
        from hcis.storage.libraries import LibraryRegistry
        from hcis.storage.vault_registry import BlobError
        from sqlalchemy import select

        version = self.session.get(SourceVersion, version_id)
        if version is None:
            return {"ready": False, "reasons": ["SOURCE_VERSION_ROW_MISSING"], "evidence": {}}
        try:
            resolved, evidence = registry.bytes_path(version)
        except BlobError as exc:
            return {"ready": False, "reasons": [f"BYTES_UNRESOLVED:{exc.code}"], "evidence": {}}
        evidence = dict(evidence)
        reasons: list[str] = []
        if evidence.get("resolved_via") != "BLOB_LOCATION":
            reasons.append(f"NOT_BLOB_LOCATION_AUTHORITY:{evidence.get('resolved_via')!r}")
        if str(version.sha256).lower() != expected_sha256:
            reasons.append("SOURCE_VERSION_SHA_DIFFERS_FROM_MEASURED_BYTES")
        blob = self.session.scalar(select(ContentBlob)
                                   .where(ContentBlob.sha256 == str(version.sha256).lower()))
        target_location = None
        if blob is None:
            reasons.append("CONTENT_BLOB_MISSING")
            evidence["blob_id"] = None
        else:
            if blob.sha256 != expected_sha256:
                reasons.append("CONTENT_BLOB_SHA_DIFFERS_FROM_MEASURED_BYTES")
            if int(blob.byte_size) != int(expected_size):
                reasons.append(f"CONTENT_BLOB_SIZE_DIFFERS:{blob.byte_size}!={expected_size}")
            locations = registry.locations_for(blob.blob_id)
            in_target = [location for location in locations
                         if str(location["library_id"]) == str(target_library_id)]
            # The vault's own layout is what makes a copy an *original*.  A staged artifact
            # that happens to live inside the same Library is recorded by the vault as a
            # second location for the same digest -- L2.1 records the bytes wherever it can
            # see them -- so counting every row would refuse every normal import as a
            # duplicate.  Readiness is a claim about the content-addressed copy, so that is
            # the row this measures, and the others are published as evidence rather than
            # silently ignored.
            canonical = [location for location in in_target
                         if str(location["relative_path"]).replace("\\", "/").startswith(
                             f"{expected_sha256[:2]}/{expected_sha256}/")]
            if not in_target:
                reasons.append("NO_PHYSICAL_LOCATION_IN_TARGET_LIBRARY")
            elif not canonical:
                reasons.append("NO_CANONICAL_LOCATION_IN_TARGET_LIBRARY")
            elif len(canonical) > 1:
                reasons.append(f"DUPLICATE_CANONICAL_LOCATION_IN_TARGET:{len(canonical)}")
            else:
                target_location = canonical[0]
            canonical_ids = {location["location_id"] for location in canonical}
            evidence.update({"blob_id": blob.blob_id, "blob_sha256": blob.sha256,
                             "blob_byte_size": blob.byte_size, "location_count": len(locations),
                             "target_library_location_count": len(in_target),
                             "canonical_location_count": len(canonical),
                             "non_canonical_target_locations": [loc["relative_path"]
                                                                for loc in in_target
                                                                if loc["location_id"]
                                                                not in canonical_ids],
                             "location_id": None if target_location is None
                             else target_location["location_id"],
                             "location_relative_path": (None if target_location is None
                                                        else target_location["relative_path"])})
        # which library the reader's global pick resolved to is context the audit wants, and
        # it is *not* a readiness clause -- byte identity makes every reachable copy of this
        # digest the same bytes by definition (§7).
        evidence["reader_pick_library_id"] = evidence.get("library_id")
        evidence["target_library_id"] = str(target_library_id)
        if (target_location is not None
                and str(evidence.get("library_id")) != str(target_library_id)):
            evidence["reader_pick_is_not_the_target_library"] = (
                "the digest is also held in the library the reader picked; the target "
                "Library's own canonical location was measured for readiness")
        root = LibraryRegistry(self.session).get(str(target_library_id))
        root_path = Path(str(root.root_path)) if root is not None else None
        final: Path | None = None
        if target_location is not None and root_path is not None:
            final = Path(str(target_location["absolute_path"]))
            if _relative_posix(root_path, final) is None:
                reasons.append("TARGET_LOCATION_PATH_OUTSIDE_LIBRARY_ROOT")
        elif target_location is not None:
            reasons.append("TARGET_LIBRARY_ROW_MISSING_FOR_LOCATION")
        if final is None:
            reasons.append("FINAL_BYTES_NOT_MEASURABLE_IN_TARGET_LIBRARY")
        elif not final.is_file():
            reasons.append("FINAL_BYTES_ABSENT")
        else:
            final_sha, final_size = sha256_of_file(final), final.stat().st_size
            evidence.update({"final_sha256": final_sha, "final_size": final_size,
                             "final_relative_path": _relative_posix(root_path, final)})
            if final_sha != expected_sha256:
                reasons.append(f"FINAL_SHA_MISMATCH:{final_sha}!={expected_sha256}")
            if final_size != int(expected_size):
                reasons.append(f"FINAL_SIZE_MISMATCH:{final_size}!={expected_size}")
            if str(final.resolve(strict=False)) == str(Path(staged_path).resolve(strict=False)):
                reasons.append("FINAL_BYTES_ARE_THE_STAGED_FILE")
            if _relative_posix(Path(str(self.staging_root)), final) is not None:
                reasons.append("FINAL_BYTES_LIVE_INSIDE_STAGING_ROOT")
        # measured, not asserted-about.  This used to be an unconditional ``False`` next to a
        # docstring claiming the staged file was never the authority -- a field that can never
        # disagree with anything is not evidence, and the test that read it was passing on the
        # constant.  It now reports the comparison the gate actually made: the copy whose bytes
        # were hashed *is* the staged artifact, or it is not.  The two directions are both
        # measured in tests/regression_rc1 (the canonical-file-is-the-staged-file case turns it
        # True; a normal handoff leaves it False).
        authority_is_staged = final is not None and str(
            Path(final).resolve(strict=False)) == str(Path(staged_path).resolve(strict=False))
        evidence["staged_path_used_as_authority"] = authority_is_staged
        evidence["authority_source"] = ("STAGED_ARTIFACT" if authority_is_staged
                                       else "BLOB_LOCATION_PHYSICAL_PATH")
        evidence["expectation_source"] = "MEASURED_STAGED_BYTES"
        return {"ready": not reasons, "reasons": reasons, "evidence": evidence}

    @property
    def staging_root(self) -> Path:
        """Resolved on first use so a service with nowhere to write fails at the write."""
        if self._staging_root_explicit is None:
            self._staging_root_explicit = default_staging_root()
        return self._staging_root_explicit

    def _vault_root(self) -> Path:
        """The configured Source Vault, or a refusal.

        The temp-directory fallback made an unresolved workspace ingest into a
        *second, orphan* vault while the database still pointed at the real one --
        invisible divergence rather than an error.
        """
        try:
            from hcis.storage.runtime import get_runtime

            resolved = get_runtime().resolve()
            if resolved.ready:
                return Path(get_runtime().vault_path())
        except Exception:
            pass
        raise DerivedDirUnresolvedError(
            "SOURCE_VAULT_UNRESOLVED: no workspace and no explicit vault root; refusing "
            "to create an orphan vault on the system drive")

    # --------------------------- gaps / watch --------------------------- #
    def create_gap(self, *, gap_type: GapType | str, description: str, subject: str,
                   dimension: dict | None = None, related_refs: list[str] | None = None,
                   severity: str = "MEDIUM", created_by: str = "COVERAGE_ENGINE") -> str:
        gap_id = str(uuid.uuid4())
        self.session.add(SourceGap(
            id=gap_id, gap_type=str(gap_type), description=description,
            dimension_json={"subject": subject, **(dimension or {})},
            related_refs_json=related_refs or [], severity=severity, status="OPEN",
            created_by=created_by))
        self.session.commit()
        self._event("GAP_OPENED", detail={"gap_id": gap_id, "gap_type": str(gap_type)})
        return gap_id

    def _subject_from_knowledge_state(self, dimension: dict, related_refs,
                                      places) -> tuple[str, str | None]:
        """Ground a search subject in the knowledge state the gap points at.

        The gap's own description is a sentence *we* wrote about our bookkeeping
        ("hypothesis '…' rests on fewer than two independent witnesses"), and it
        contains words short enough to pass the length gates — mining it would
        send noise such as ``hypothesis`` to an institution and call it a query.
        So the subject is taken from the excerpt the producer stored, else from
        the linked hypothesis statement, else from the places that statement's
        own research question declares.
        """
        from hcis.domain.models import Hypothesis, ResearchQuestion
        texts = [str((dimension or {}).get("statement_excerpt") or "")]
        collected_places = list(places or [])
        for ref in (related_refs or []):
            hypothesis = self.session.get(Hypothesis, ref)
            if hypothesis is None:
                continue
            texts.append(hypothesis.statement or "")
            question = self.session.get(ResearchQuestion, hypothesis.research_question_id)
            scope = (question.scope_json or {}) if question else {}
            place = scope.get("place")
            collected_places += ([place] if isinstance(place, str) else list(place or []))
            collected_places += [str(e) for e in (scope.get("entities") or [])]
        for text in texts:
            subject, origin = derive_subject(text, scope_places=collected_places)
            if subject:
                return subject, origin
        subject, origin = derive_subject(" ".join(str(p) for p in collected_places),
                                         scope_places=collected_places)
        return subject, origin

    async def source_gap_search(self, gap: dict | str, *, providers: Iterable[str] | None = None,
                               privacy_class: str | None = None, limit: int = 10) -> dict:
        """Three-sided search from a gap: confirming, contradicting, independent.

        docs/24 §12 forbids searching only for corroboration, so the three intents
        are generated together and each is stored as its own ``AcquisitionQuery``
        row with its ``intent`` recorded.
        """
        row = None
        if isinstance(gap, str):
            row = self.session.get(SourceGap, gap)
            if row is None:
                raise KeyError(f"no gap {gap}")
            gap = {"id": row.id, "gap_type": row.gap_type, "description": row.description,
                   "subject": (row.dimension_json or {}).get("subject"),
                   "subject_origin": (row.dimension_json or {}).get("subject_origin"),
                   "statement_excerpt": (row.dimension_json or {}).get("statement_excerpt"),
                   "statement_excerpt": (row.dimension_json or {}).get("statement_excerpt"),
                   "scope": (row.dimension_json or {}).get("scope") or {},
                   "related_refs": row.related_refs_json or []}
        scope = gap.get("scope") or {}
        places = ([scope.get("place")] if isinstance(scope.get("place"), str)
                  else list(scope.get("places") or [])) or list(gap.get("places") or [])
        if not gap.get("subject"):
            # A gap without a compact subject used to be handed to the planner as
            # its own sentence, which the outbound invariants then refused — so no
            # research-state gap could ever start a search. The subject is now
            # projected from text the product already wrote; a gap that yields no
            # searchable term is refused loudly instead of being given an invented
            # one, and the derivation is recorded so the pairing stays auditable.
            subject, origin = derive_subject(gap.get("statement_excerpt") or "",
                                             scope_places=places,
                                             privacy_class=privacy_class or self.privacy_class)
            if not subject:
                # Legacy rows carry no excerpt: go and read the knowledge state the
                # gap actually points at, instead of mining our own English
                # bookkeeping sentence for a word that happens to be short enough.
                subject, origin = self._subject_from_knowledge_state(
                    (row.dimension_json if row is not None else None) or {},
                    gap.get("related_refs") or [], places)
            gap["subject"], gap["subject_origin"] = subject, origin
            if subject and row is not None:
                row.dimension_json = {**(row.dimension_json or {}),
                                      "subject": subject, "subject_origin": origin}
                self.session.commit()
        elif not gap.get("subject_origin"):
            gap["subject_origin"] = "DECLARED_ON_GAP_ROW"
        if not gap.get("subject"):
            self._event("GAP_SEARCH_REFUSED_NO_SUBJECT",
                        detail={"gap_id": gap.get("id"), "gap_type": gap.get("gap_type"),
                                "description_chars": len(gap.get("description") or ""),
                                "reason": "no searchable subject derivable from this gap"})
        plans = plan_for_gap(gap, privacy_class=privacy_class or self.privacy_class)
        runs = {}
        for plan in plans:
            summary = await self.run_search(plan, providers=providers, limit=limit,
                                          gap_ref=gap.get("id"), intent=plan.intent)
            runs[plan.intent] = {"query_id": summary["query_id"],
                                 "candidates_stored": summary["candidates_stored"],
                                 "providers": {p: {k: v for k, v in r.items()
                                                   if k != "candidates_detail"}
                                               for p, r in summary["providers"].items()}}
        intents = sorted(runs)
        if set(intents) != {"CONFIRMING", "CONTRADICTING", "INDEPENDENT"}:
            raise AcquisitionFlowError(
                f"GAP_SEARCH_NOT_THREE_SIDED:{intents}:refusing to record a one-sided search")
        if isinstance(gap.get("id"), str) and gap.get("id"):
            row = self.session.get(SourceGap, gap["id"])
            if row is not None:
                row.status = "SEARCHED"
                self.session.commit()
        result = {"gap": gap, "plans": [p.to_dict() for p in plans], "runs": runs,
                  "intents_covered": intents,
                  "bias_guard": "confirming + contradicting + independent generated together "
                                "(docs/24 §12, gate A9)"}
        self._event("GAP_SEARCHED", detail={"gap_id": gap.get("id"), "intents": intents})
        self.session.commit()
        return result

    def register_watch(self, *, provider_id: str, query: dict,
                      cadence: str = "MANUAL") -> dict:
        """Source-watch definition (docs/24 §13). RC0 stores it; nothing polls."""
        watch_id = str(uuid.uuid4())
        self.session.add(SourceWatch(id=watch_id, provider_id=provider_id,
                                     query_json=query, cadence=cadence, status="HOOK_ONLY"))
        self.session.commit()
        return {"watch_id": watch_id, "status": "HOOK_ONLY",
                "note": "RC0 keeps the hook; background polling is a post-RC0 capability"}

    async def check_watch(self, watch_id: str) -> dict:
        """One-shot manual check of a stored watch, on demand only."""
        row = self.session.get(SourceWatch, watch_id)
        if row is None:
            raise KeyError(f"no watch {watch_id}")
        summary = await self.run_search(row.query_json.get("terms") or row.query_json.get("q") or "",
                                       providers=[row.provider_id], store=True)
        row.last_checked_at = datetime.now(timezone.utc)
        self.session.commit()
        return {"watch_id": watch_id, "checked_at": row.last_checked_at.isoformat(),
                "cadence": row.cadence, "result": {
                    p: {k: v for k, v in r.items() if k != "candidates_detail"}
                    for p, r in summary["providers"].items()}}

    # --------------------------- health -------------------------------- #
    async def health_all(self, *, providers: Iterable[str] | None = None) -> dict:
        provider_ids = list(providers) if providers else sorted(self.connectors)
        out = {}
        for provider_id in provider_ids:
            connector = self.connector(provider_id)
            try:
                out[provider_id] = await connector.health_check()
            except (httpx.HTTPError, ProviderBlockedError, KeyError, ValueError) as exc:
                out[provider_id] = {"provider_id": provider_id,
                                    "status": ComponentHealth.BLOCKED_EXTERNAL.value,
                                    "reason": f"{type(exc).__name__}: {exc}"}
        return {"providers": out,
                "blocked_external": [p for p, r in out.items()
                                     if r.get("status") == ComponentHealth.BLOCKED_EXTERNAL.value],
                "rate_limit_state": ratelimit.summarise(),
                "at": datetime.now(timezone.utc).isoformat()}

    async def close(self) -> None:
        for connector in self.connectors.values():
            try:
                await connector.aclose()
            except Exception:  # closing a never-opened client is not an error
                continue


__all__ = ["AcquisitionService", "AcquisitionFlowError", "assert_acquisition_transition",
           "ACQUISITION_TRANSITIONS", "STATE_TO_JOB_STATUS", "stage_download_bytes",
           "default_staging_root", "sha256_of_file", "AUTH_REQUIRED_STATUSES"]
