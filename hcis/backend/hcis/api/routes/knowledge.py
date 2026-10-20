"""Knowledge browsing: entities, events, claims, facts, conflicts, variants, genealogy."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, String, cast
from sqlalchemy.orm import Session

from hcis.api.deps import get_session
from hcis.core.enums_ext import GapType
from hcis.domain.models import (Alias, Claim, ConflictGroup, Entity, EntityMention, EventCandidate,
                                Evidence, FactCandidate, Observation, SourceLocation, SourceVersion)
from hcis.domain.models_ext import Adjudication, IndependenceCluster, MissingnessState, VariantGroup
from hcis.services.coverage import CoverageEngine
from hcis.services.entity_resolution import EntityResolutionService
from hcis.services.epistemics import EpistemicService, topic_key, value_signature
from hcis.services.genealogy import GenealogyService
from hcis.services.variants import VariantDetector

router = APIRouter(prefix="/api", tags=["knowledge"])


# --------------------------------------------------------------------------- entities
@router.get("/entities")
def list_entities(query: str | None = None, entity_type: str | None = None, limit: int = 100,
                  session: Session = Depends(get_session)):
    """Entity list with BOTH counts, because the screen's whole point (spec 06 §3) is
    that raw and independent are shown together.

    The rows used to be flat ``{id, label, mentions}`` while the page read
    ``e.entity.entity_id`` / ``e.source_count_independent`` / ``e.mentions.length`` —
    i.e. it only ever rendered in mock mode. Keys now carry both spellings and the
    aggregation is three queries for the page, not N per row.
    """
    rows = list(session.scalars(select(Entity).order_by(Entity.entity_type)).all())
    if entity_type:
        rows = [r for r in rows if r.entity_type == entity_type]
    if query:
        rows = [r for r in rows if query in (r.canonical_label or "")]
    page = rows[:limit]
    ids = [e.id for e in page]

    mention_counts: dict[str, int] = {}
    version_ids: dict[str, set[str]] = {}
    loci_by_entity: dict[str, set[str]] = {}
    if ids:
        for entity_id, loc_id, version_id in session.execute(
                select(EntityMention.entity_id, EntityMention.source_location_id,
                       SourceLocation.source_version_id)
                .join(SourceLocation, SourceLocation.id == EntityMention.source_location_id)
                .where(EntityMention.entity_id.in_(ids))):
            mention_counts[entity_id] = mention_counts.get(entity_id, 0) + 1
            version_ids.setdefault(entity_id, set()).add(version_id)
            loci_by_entity.setdefault(entity_id, set()).add(loc_id)

    all_loci = {loc for loci in loci_by_entity.values() for loc in loci}
    claim_by_location: dict[str, int] = {}
    if all_loci:
        claim_by_location = dict(session.execute(
            select(Claim.source_location_id, func.count(Claim.id))
            .where(Claim.source_location_id.in_(all_loci))
            .group_by(Claim.source_location_id)).all())

    cluster_index = CoverageEngine(session).cluster_index()
    out = []
    for e in page:
        versions = version_ids.get(e.id, set())
        independent = {cluster_index.get(v, v) for v in versions}
        claims = sum(claim_by_location.get(loc, 0) for loc in loci_by_entity.get(e.id, set()))
        out.append({"entity_id": e.id, "id": e.id, "entity_type": e.entity_type, "type": e.entity_type,
                    "canonical_label": e.canonical_label, "label": e.canonical_label,
                    "status": e.status, "confidence": e.confidence,
                    "canonical_entity_id": e.canonical_entity_id,
                    "mentions": mention_counts.get(e.id, 0),
                    "source_count_raw": len(versions),
                    "source_count_independent": len(independent),
                    "claims": claims})
    return {"entities": out, "total": len(rows)}


@router.get("/entities/{entity_id}")
def entity_detail(entity_id: str, session: Session = Depends(get_session)):
    try:
        return EntityResolutionService(session).entity_view(entity_id)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "ENTITY_NOT_FOUND"}) from exc


@router.get("/entities/{entity_id}/candidates")
def entity_candidates(entity_id: str, session: Session = Depends(get_session)):
    entity = session.get(Entity, entity_id)
    if entity is None:
        raise HTTPException(404, detail={"code": "ENTITY_NOT_FOUND"})
    return {"entity_id": entity_id, "label": entity.canonical_label,
            "candidates": EntityResolutionService(session).candidates(
                entity.canonical_label, context={"entity_type": entity.entity_type}),
            "note": "candidates only; merging requires recorded evidence"}


@router.post("/entities/merge")
def merge_entities(request: dict, session: Session = Depends(get_session)):
    try:
        return EntityResolutionService(session).merge(
            request["canonical_entity_id"], request.get("source_entity_ids", []),
            request.get("reason", ""), evidence_refs=request.get("evidence_refs"),
            actor=request.get("actor", "USER"), lock_level=request.get("lock_level", "SOFT"))
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "ENTITY_NOT_FOUND"}) from exc


@router.post("/entities/split")
def split_entities(request: dict, session: Session = Depends(get_session)):
    assignments = request.get("assignments") or {}
    if isinstance(assignments, list):
        assignments = {item["mention_id"]: item["target_entity_id"] for item in assignments}
    try:
        return EntityResolutionService(session).split(
            request["source_entity_id"], assignments, request.get("reason", ""),
            new_entities=request.get("new_entities"), actor=request.get("actor", "USER"))
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "ENTITY_NOT_FOUND"}) from exc


@router.post("/entities/{entity_id}/relink")
def relink_mention(entity_id: str, request: dict, session: Session = Depends(get_session)):
    try:
        return EntityResolutionService(session).relink(request["mention_id"], entity_id,
                                                      request.get("reason", ""))
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "MENTION_OR_ENTITY_NOT_FOUND"}) from exc


@router.get("/entity-resolution/proposals")
def merge_proposals(session: Session = Depends(get_session)):
    return EntityResolutionService(session).resolve_mentions()


# ----------------------------------------------------------------------------- events
@router.get("/events")
def list_events(limit: int = 200, session: Session = Depends(get_session)):
    rows = session.scalars(select(EventCandidate).limit(limit)).all()
    return {"events": [{"event_id": e.id, "id": e.id, "label": e.event_type or e.id,
                        "event_type": e.event_type, "type": e.event_type,
                        "time_start": e.time_start, "time_end": e.time_end,
                        "time": [e.time_start, e.time_end],
                        "places": e.location_refs, "participants": e.participant_refs,
                        "status": e.status, "confidence": e.confidence} for e in rows]}


@router.get("/events/{event_id}")
def event_detail(event_id: str, session: Session = Depends(get_session)):
    event = session.get(EventCandidate, event_id)
    if event is None:
        raise HTTPException(404, detail={"code": "EVENT_NOT_FOUND"})

    from hcis.api.views import attested_evidence_id, evidence_ref, locator_dict, locator_label, locus_text
    from hcis.domain.models import HistoricalDate, Source, TextLayer, TextualVariant
    from hcis.domain.models_ext import ExtractionRun

    # "claims belonging to this event" has no indexed link — events only carry
    # time/place/participant refs — so narrow by the recorded time expression inside SQL
    # instead of materialising every claim.
    needle = event.time_start or event.time_end
    if needle:
        claim_rows = list(session.scalars(select(Claim).where(
            cast(Claim.object_json, String).like(f'%"{needle}"%')).limit(200)).all())
    else:
        claim_rows = []
    claim_ids = {c.id for c in claim_rows}
    conflicts = list(session.scalars(select(ConflictGroup).where(
        ConflictGroup.topic_key.in_({topic_key(c) for c in claim_rows} or {"-1"}))).all()) if claim_ids else []
    groups_by_topic = {g.topic_key: g for g in conflicts}

    def _claim_summary(c: Claim) -> dict:
        location = session.get(SourceLocation, c.source_location_id)
        version = session.get(SourceVersion, location.source_version_id) if location else None
        source = session.get(Source, version.source_id) if version else None
        subject = session.get(Entity, c.subject_ref) if c.subject_ref else None
        quote = (c.object_json or {}).get("quote")
        modern = None
        for layer in session.scalars(select(TextLayer).where(
                TextLayer.source_location_id == c.source_location_id)).all():
            if layer.layer_type in ("MODERN_LANGUAGE_EXPLANATION", "TRANSLATION") and (layer.content or "").strip():
                modern = layer.content.strip()
                break
        return {"claim_id": c.id, "text": modern or quote or (c.predicate or ""),
                "epistemic_status": c.epistemic_status, "subject_ref": c.subject_ref,
                "subject_label": subject.canonical_label if subject else None,
                "predicate": c.predicate, "confidence": c.confidence,
                "locator_label": locator_label(location) if location else "无位置记录",
                "source_title": (source.canonical_title if source else None)
                                or (version.filename if version else "—"),
                "version_id": version.id if version else ""}

    claims = [_claim_summary(c) for c in claim_rows[:60]]

    supporting, contradicting = [], []
    cluster_index = CoverageEngine(session).cluster_index()
    for c in claim_rows:
        location = session.get(SourceLocation, c.source_location_id)
        version = session.get(SourceVersion, location.source_version_id) if location else None
        evidence = evidence_ref(session, location,
                                evidence_id=attested_evidence_id(session, claim_id=c.id,
                                                                 relation="SUPPORTS"),
                                relation="SUPPORTS", confidence=c.confidence)
        if evidence is None:
            continue
        if version is not None:
            evidence["independence_cluster"] = cluster_index.get(version.id, version.id)
        group = groups_by_topic.get(topic_key(c))
        # the side is decided by the recorded value against the group's majority, never by
        # the epistemic label: a RUMORED claim can still agree with what the others say
        if group is None:
            supporting.append(evidence)
        else:
            peers = [session.get(Claim, ref) for ref in (group.member_refs or [])]
            peers = [p for p in peers if p is not None]
            counts: dict[str, int] = {}
            for peer in peers:
                sig = value_signature(peer)
                counts[sig] = counts.get(sig, 0) + 1
            majority = max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0] if counts else ""
            (supporting if value_signature(c) == majority else contradicting).append(evidence)

    time_range, places, actors = [], [], []
    seen_loci = {c.source_location_id for c in claim_rows}
    if seen_loci:
        for d in session.scalars(select(HistoricalDate).where(
                HistoricalDate.source_location_id.in_(seen_loci))).all():
            time_range.append({"date_id": d.id, "original_expression": d.original_expression,
                               "calendar_system": d.calendar_system, "reign_title": d.reign_title,
                               "reign_year": d.reign_year, "normalized_start": d.normalized_start,
                               "normalized_end": d.normalized_end,
                               "confidence": d.confidence,
                               "status": "UNKNOWN" if not d.normalized_start else "CANDIDATE"})
    for ref in event.location_refs or []:
        entity = session.get(Entity, str(ref))
        places.append({"place_id": str(ref), "label": (entity.canonical_label if entity else str(ref)),
                       "unresolved": entity is None, "evidence": None})
    for ref in event.participant_refs or []:
        entity = session.get(Entity, str(ref))
        actors.append({"entity_id": str(ref), "label": (entity.canonical_label if entity else str(ref)),
                       "role": "参与记录（事件表未区分角色）",
                       "confidence": entity.confidence if entity else 0.0})

    variants = []
    if seen_loci:
        for variant in session.scalars(select(TextualVariant).where(
                TextualVariant.source_location_id.in_(list(seen_loci) or ["-1"]))).all():
            vloc = session.get(SourceLocation, variant.source_location_id)
            vver = session.get(SourceVersion, vloc.source_version_id) if vloc else None
            vsrc = session.get(Source, vver.source_id) if vver else None
            variants.append({"variant_id": variant.id, "variant_group_id": variant.variant_group_id,
                             "variant_text": variant.variant_text, "variant_type": variant.variant_type,
                             "confidence": variant.confidence,
                             "locator": locator_dict(vloc) if vloc else {},
                             "locator_label": locator_label(vloc) if vloc else "—",
                             "source_title": ((vsrc.canonical_title if vsrc else None)
                                              or (vver.filename if vver else None) or "—"),
                             "version_id": vver.id if vver else None,
                             "edition": vver.edition if vver else None})

    missing = session.scalars(select(MissingnessState).where(
        MissingnessState.subject_ref.in_(list(claim_ids | {g.id for g in conflicts}) or ["-1"]))).all()
    unresolved_issues = ([{"code": "TIME_UNRESOLVED",
                           "message": "事件时间来自原文表述，尚未解析为公历区间。",
                           "missingness": "PARTIALLY_OBSERVED"}]
                         if (event.time_start and not time_range) else [])
    unresolved_issues += [{"code": "MISSINGNESS", "message": m.reason or "维度记录不完整",
                           "missingness": m.status} for m in missing[:10]]
    if not claim_rows:
        unresolved_issues.append({"code": "NO_LINKED_CLAIMS",
                                  "message": "没有 claim 通过已记录的时间表述与该事件相关联；"
                                             "空不等于无记载，只等于当前无可回指的句子。",
                                  "missingness": "UNOBSERVED"})

    provenance = {"provider": None, "model_name": None, "model_version": None,
                  "prompt_version": None, "rule_version": None, "extraction_run_id": None,
                  "created_at": event.created_at.isoformat() if event.created_at else None,
                  "derived": True,
                  "note": "事件行未记录产生它的 ExtractionRun，因此无法声明具体模型/规则版本"}
    run_ids = {c.extraction_run_id for c in claim_rows if c.extraction_run_id}
    if run_ids:
        run = session.get(ExtractionRun, sorted(run_ids)[0])
        if run is not None:
            provenance = {"provider": run.provider_id, "model_name": run.model_id,
                          "model_version": run.extraction_schema_version,
                          "prompt_version": run.prompt_version, "rule_version": run.rule_version,
                          "extraction_run_id": run.id,
                          "created_at": run.created_at.isoformat() if run.created_at else None,
                          "derived": True,
                          "note": "以下版本取自关联 claim 的 ExtractionRun（事件本身没有独立运行记录）"}

    return {"event": {"event_id": event.id, "id": event.id, "label": event.event_type or event.id,
                      "event_type": event.event_type, "time_start": event.time_start,
                      "time_end": event.time_end, "status": event.status,
                      "confidence": event.confidence,
                      "description": None, "provenance": provenance},
            "time_range": time_range,
            "places": places, "actors": actors,
            "claims": claims,
            "supporting_evidence": supporting[:40], "contradicting_evidence": contradicting[:40],
            "unresolved_issues": unresolved_issues,
            "conflicts": [{"conflict_id": g.id, "topic_key": g.topic_key, "status": g.status,
                           "member_count": len(g.member_refs or []), "sides": None,
                           "summary": f"{g.topic_key}：{len(g.member_refs or [])} 条记录"}
                          for g in conflicts[:20]],
            "variants": variants[:20],
            "missingness": [{"status": m.status, "reason": m.reason} for m in missing]}


# ---------------------------------------------------------------------- claims / facts
@router.get("/claims")
def list_claims(epistemic_status: str | None = None, limit: int = 200,
                session: Session = Depends(get_session)):
    from hcis.api import views

    rows = list(session.scalars(select(Claim).limit(limit * 3)).all())
    if epistemic_status:
        rows = [r for r in rows if r.epistemic_status == epistemic_status]
    out = []
    for claim in rows[:limit]:
        location = session.get(SourceLocation, claim.source_location_id)
        quote = (claim.object_json or {}).get("quote") or (
            views.locus_text(session, location) if location else "") or claim.predicate or ""
        ref = views.evidence_ref(session, location,
                                 evidence_id=views.attested_evidence_id(session, claim_id=claim.id),
                                 original_text=quote, relation="QUOTED",
                                 confidence=claim.confidence, layer_id=claim.text_layer_id)
        out.append({"claim_id": claim.id, "id": claim.id,
                    "subject": claim.subject_ref, "predicate": claim.predicate,
                    "epistemic_status": claim.epistemic_status, "confidence": claim.confidence,
                    "text": quote[:220], "object": claim.object_json,
                    "location_id": claim.source_location_id, "layer_id": claim.text_layer_id,
                    "source_version_id": location.source_version_id if location else None,
                    "source_title": ref["source_title"] if ref else None,
                    "locator_label": ref["locator_label"] if ref else "無定位",
                    "evidence": ref})
    return {"claims": out,
            "banner": "a Claim is what a source asserts; it is not an established historical fact"}


def _fact_summary(session: Session, fact: FactCandidate) -> dict:
    """The card shape the claim/fact screens render.

    ``statement`` is assembled from the recorded subject/predicate/value — there is no
    free-text statement column, and nothing here may read like a sentence the sources
    wrote.
    """
    subject = fact.subject_ref or ""
    entity = session.get(Entity, subject) if subject else None
    value = (fact.object_json or {}).get("value")
    if isinstance(value, dict):
        value = value.get("original_value") or value.get("parsed_value")
    parts = [(entity.canonical_label if entity else subject) or "（无主语）",
             fact.predicate or "（无谓词）"]
    if value not in (None, ""):
        parts.append(str(value))
    return {"fact_candidate_id": fact.id, "id": fact.id,
            "statement": " · ".join(parts) + "（由记录字段拼装，非原文句子）",
            "status": fact.status, "confidence": fact.confidence,
            "raw_source_count": (fact.object_json or {}).get("raw_claim_count"),
            "independent_cluster_count": (fact.object_json or {}).get("independent_cluster_count")}


def _claim_view(session: Session, claim: Claim) -> dict:
    """The flat payload ``ClaimDetail.tsx`` renders, built only from recorded rows.

    The route used to return a nested ``{claim, source, location}`` shape while the page
    read ``c.confidence`` / ``c.locator`` / ``c.supporting`` — so every claim screen
    crashed on real data (``toFixed`` of undefined) and the sweep never saw it because no
    route check opened a detail page.
    """
    from hcis.api.views import attested_evidence_id, evidence_ref, locator_dict, locator_label, locus_text
    from hcis.domain.models import ConflictGroup, Source, SourceCriticismProfile, TextLayer, TextualVariant
    from hcis.domain.models_ext import ExtractionRun

    location = session.get(SourceLocation, claim.source_location_id)
    version = session.get(SourceVersion, location.source_version_id) if location else None
    source = session.get(Source, version.source_id) if version else None
    quote = (claim.object_json or {}).get("quote") or (locus_text(session, location) if location else "")

    # the readable rewrite exists only if a translation/modern-language layer was recorded
    modern = None
    for layer in session.scalars(select(TextLayer).where(
            TextLayer.source_location_id == claim.source_location_id)).all():
        if layer.layer_type in ("MODERN_LANGUAGE_EXPLANATION", "TRANSLATION"):
            modern = (getattr(layer, "content", None) or "").strip() or None
            if modern:
                break

    subject_entity = session.get(Entity, claim.subject_ref) if claim.subject_ref else None
    self_ref = evidence_ref(session, location,
                            evidence_id=attested_evidence_id(session, claim_id=claim.id,
                                                             relation="SUPPORTS"),
                            original_text=quote or None, relation="SUPPORTS",
                            confidence=claim.confidence)
    topic = topic_key(claim)

    groups = list(session.scalars(select(ConflictGroup).where(ConflictGroup.topic_key == topic))) if topic else []
    conflicts = [{"conflict_id": g.id, "topic_key": g.topic_key, "status": g.status} for g in groups]
    member_ids = sorted({ref for g in groups for ref in (g.member_refs or []) if isinstance(ref, str)})
    supporting, contradicting = ([self_ref] if self_ref else []), []
    for other_id in [m for m in member_ids if m != claim.id][:40]:
        other = session.get(Claim, other_id)
        if other is None:
            continue
        loc = session.get(SourceLocation, other.source_location_id)
        ref = evidence_ref(session, loc,
                           evidence_id=attested_evidence_id(session, claim_id=other.id,
                                                            relation="SUPPORTS"),
                           relation="SUPPORTS", confidence=other.confidence)
        if ref is None:
            continue
        same = (other.object_json or {}).get("value") == (claim.object_json or {}).get("value")
        (supporting if same else contradicting).append(ref)

    # the recorded Evidence link is the authoritative claim→fact edge; matching on
    # subject/predicate alone lost every claim whose subject_ref was NULL (SQL NULL is
    # never equal to anything, so those claims reported "no fact candidate")
    fact_ids = {e.fact_candidate_id for e in session.scalars(select(Evidence).where(
        Evidence.claim_id == claim.id)).all() if e.fact_candidate_id}
    facts = list(session.scalars(select(FactCandidate).where(
        FactCandidate.id.in_(list(fact_ids) or ["-1"]))).all())
    if not facts:
        facts = list(session.scalars(select(FactCandidate).where(
            FactCandidate.subject_ref == (claim.subject_ref or ""),
            FactCandidate.predicate == (claim.predicate or ""))).all())
    related = [_fact_summary(session, f) for f in facts[:12]]

    variants = []
    if location is not None:
        peers = list(session.scalars(select(SourceLocation.id).where(
            SourceLocation.source_version_id == location.source_version_id,
            SourceLocation.block_id == location.block_id)).all()) if location.block_id else []
        for variant in session.scalars(select(TextualVariant).where(
                TextualVariant.source_location_id.in_(peers or ["-1"]))).all():
            vloc = session.get(SourceLocation, variant.source_location_id)
            vver = session.get(SourceVersion, vloc.source_version_id) if vloc else None
            vsrc = session.get(Source, vver.source_id) if vver else None
            variants.append({"variant_id": variant.id, "variant_group_id": variant.variant_group_id,
                             "variant_text": variant.variant_text, "variant_type": variant.variant_type,
                             "confidence": variant.confidence,
                             "locator": locator_dict(vloc) if vloc else {},
                             "locator_label": locator_label(vloc) if vloc else "—",
                             "source_title": ((vsrc.canonical_title if vsrc else None)
                                              or (vver.filename if vver else None) or "—"),
                             "version_id": vver.id if vver else None,
                             "edition": vver.edition if vver else None})

    profile = session.scalars(select(SourceCriticismProfile).where(
        SourceCriticismProfile.source_version_id == (version.id if version else ""))).first() if version else None
    run = session.get(ExtractionRun, claim.extraction_run_id) if claim.extraction_run_id else None
    return {
        "claim_id": claim.id, "text": modern or quote or (claim.predicate or ""),
        "epistemic_status": claim.epistemic_status,
        "subject_ref": claim.subject_ref,
        "subject_label": subject_entity.canonical_label if subject_entity else None,
        "predicate": claim.predicate, "object_json": claim.object_json or {},
        "confidence": claim.confidence, "extraction_run_id": claim.extraction_run_id,
        "source_location_id": claim.source_location_id,
        "locator": locator_dict(location) if location else {},
        "locator_label": locator_label(location) if location else "无位置记录",
        "quote": quote or "", "modern_language_present": bool(modern),
        "original_language": (source.language if source else None) or "—",
        "source_id": (source.id if source else None) or (version.source_id if version else ""),
        "source_title": (source.canonical_title if source else None)
                        or (version.filename if version else "—"),
        "version_id": version.id if version else "",
        "edition": version.edition if version else None,
        "privacy_class": version.privacy_class if version else None,
        "criticism": {"authenticity_status": profile.authenticity_status if profile else "UNKNOWN",
                      "independence_status": profile.independence_status if profile else "UNKNOWN",
                      "known_biases": list(profile.known_biases or []) if profile else [],
                      "contemporaneity": profile.contemporaneity if profile else None,
                      "directness": profile.directness if profile else None,
                      "confidence": profile.confidence if profile else 0.0},
        "supporting": supporting, "contradicting": contradicting,
        "related_fact_candidates": related, "conflicts": conflicts,
        "variants": variants[:20],
        "provenance": {"provider": run.provider_id if run else None,
                       "model_name": run.model_id if run else None,
                       "model_version": run.extraction_schema_version if run else None,
                       "prompt_version": run.prompt_version if run else None,
                       "rule_version": run.rule_version if run else None,
                       "extraction_run_id": run.id if run else claim.extraction_run_id,
                       "created_at": (run.created_at.isoformat() if run and run.created_at else None),
                       "derived": True,
                       "note": None if run else "该 claim 没有对应的 ExtractionRun 行，无法说明产生它的模型与规则版本"},
    }


@router.get("/claims/{claim_id}")
def claim_detail(claim_id: str, session: Session = Depends(get_session)):
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(404, detail={"code": "CLAIM_NOT_FOUND"})
    location = session.get(SourceLocation, claim.source_location_id)
    version = session.get(SourceVersion, location.source_version_id) if location else None
    structure = __import__("hcis.services.structure", fromlist=["StructureService"]).StructureService(session)
    chain = structure.trace_to_original(claim.text_layer_id) if claim.text_layer_id else []
    evidence = session.scalars(select(Evidence).where(Evidence.claim_id == claim_id)).all()
    return {**_claim_view(session, claim),
            "banner": "这是「某来源的主张」，不是自动认定的历史事实 / this is what a source claims, "
                      "not an established fact",
            "claim": {"id": claim.id, "subject": claim.subject_ref, "predicate": claim.predicate,
                      "object": claim.object_json, "epistemic_status": claim.epistemic_status,
                      "confidence": claim.confidence, "extraction_run_id": claim.extraction_run_id},
            "source": {"version_id": version.id if version else None,
                       "sha256": version.sha256 if version else None,
                       "filename": version.filename if version else None,
                       "privacy_class": version.privacy_class if version else None},
            "location": {"id": location.id if location else None, "page": location.page if location else None,
                         "block_id": location.block_id if location else None,
                         "char_start": location.char_start if location else None,
                         "char_end": location.char_end if location else None,
                         "quote": (claim.object_json or {}).get("quote")},
            "layer_provenance": {"layer_id": claim.text_layer_id, "chain": chain,
                                 "extracted_from": chain[0]["layer_type"] if chain else None,
                                 "is_translation": bool(chain) and chain[0]["layer_type"] == "TRANSLATION"},
            "evidence": [{"id": e.id, "type": e.evidence_type, "confidence": e.confidence} for e in evidence],
            "hearsay_guard": {"can_auto_verify": False,
                              "reason": "source assertions never become VERIFIED directly"}}


@router.get("/fact_candidates")
def list_facts(status: str | None = None, limit: int = 200, session: Session = Depends(get_session)):
    rows = list(session.scalars(select(FactCandidate).limit(limit * 2)).all())
    if status:
        rows = [r for r in rows if r.status == status]
    return {"facts": [{"id": f.id, "subject": f.subject_ref, "predicate": f.predicate, "status": f.status,
                       "confidence": f.confidence, "method_version": f.method_version,
                       "raw_source_count": (f.object_json or {}).get("raw_claim_count"),
                       "independent_cluster_count": (f.object_json or {}).get("independent_cluster_count"),
                       "hearsay_only": (f.object_json or {}).get("hearsay_only")} for f in rows[:limit]]}


@router.get("/fact_candidates/{fact_id}")
def fact_detail(fact_id: str, session: Session = Depends(get_session)):
    fact = session.get(FactCandidate, fact_id)
    if fact is None:
        raise HTTPException(404, detail={"code": "FACT_NOT_FOUND"})

    from hcis.api.views import evidence_ref, locator_label, locus_text
    from hcis.domain.models import Source, SourceRelation, SourceVersion
    from hcis.domain.models_ext import ExtractionRun, IndependenceCluster

    payload = fact.object_json or {}
    cluster_index = CoverageEngine(session).cluster_index()
    evidence = list(session.scalars(select(Evidence).where(
        Evidence.fact_candidate_id == fact_id)).all())
    # RC0 F7 不变量第 3 条实测：`Evidence.fact_candidate_id` 在本工作区 2742 条证据里
    # **一条都没被写过**（0/2742），于是每条事实详情页都显示"支持证据 0 条 / 主张 0 条"，
    # 而同一份响应里 raw_source_count=433 —— 聚合数在、可回证的行不在，这是证据死端。
    # 修法不造链接：事实行自己就存着成员 `source_location_ids`（这条 433 个），
    # 按**产品已经写下的那批位置**把主张与其证据读回来，并把这条推导路径显名标出来。
    aggregation: dict | None = None
    if not evidence:
        stored_locations = [x for x in (payload.get("source_location_ids") or []) if x]
        if stored_locations:
            member_claim_ids = list(session.scalars(
                select(Claim.id).where(Claim.source_location_id.in_(stored_locations))))
            if member_claim_ids:
                evidence = list(session.scalars(
                    select(Evidence).where(Evidence.claim_id.in_(member_claim_ids))))
                aggregation = {"mode": "via_fact_stored_source_location_ids",
                               "locations_declared_by_fact": len(stored_locations),
                               "member_claims_found": len(member_claim_ids),
                               "evidence_rows_found": len(evidence),
                               "direct_fact_evidence_rows": 0,
                               "note": "这些证据不是挂在事实上的行，而是事实自己声明的那批 SourceLocation "
                                       "上的主张之证据；推导路径原样公开，不冒充直接链接"}

    def _ref_for(item: Evidence, relation: str) -> dict | None:
        claim = session.get(Claim, item.claim_id) if item.claim_id else None
        if claim is not None:
            location = session.get(SourceLocation, claim.source_location_id)
            version = session.get(SourceVersion, location.source_version_id) if location else None
            ref = evidence_ref(session, location, evidence_id=item.id, relation=relation,
                               original_text=(claim.object_json or {}).get("quote"),
                               confidence=item.confidence or claim.confidence)
            if ref and version is not None:
                ref["independence_cluster"] = cluster_index.get(version.id, version.id)
            return ref
        observation = session.get(Observation, item.observation_id) if item.observation_id else None
        if observation is None:
            return None
        location = session.get(SourceLocation, observation.source_location_id)
        return evidence_ref(session, location, evidence_id=item.id, relation=relation,
                            original_text=str(observation.original_value_json or ""),
                            confidence=item.confidence)

    supporting, contradicting, claims_seen = [], [], {}
    for item in evidence:
        claim = session.get(Claim, item.claim_id) if item.claim_id else None
        if item.evidence_type == "CONTRADICTS":
            ref = _ref_for(item, "CONTRADICTS")
            if ref:
                contradicting.append(ref)
        else:
            ref = _ref_for(item, "SUPPORTS")
            if ref:
                supporting.append(ref)
        if claim is not None and claim.id not in claims_seen:
            location = session.get(SourceLocation, claim.source_location_id)
            version = session.get(SourceVersion, location.source_version_id) if location else None
            source = session.get(Source, version.source_id) if version else None
            claims_seen[claim.id] = {
                "claim_id": claim.id,
                "text": (claim.object_json or {}).get("quote") or locus_text(session, location)
                        or (claim.predicate or ""),
                "epistemic_status": claim.epistemic_status, "subject_ref": claim.subject_ref,
                "predicate": claim.predicate, "confidence": claim.confidence,
                "locator_label": locator_label(location) if location else "无位置记录",
                "source_title": (source.canonical_title if source else None)
                                or (version.filename if version else "—"),
                "version_id": version.id if version else ""}

    member_versions = {ref["version_id"] for ref in supporting + contradicting if ref.get("version_id")}
    by_cluster: dict[str, list[str]] = {}
    for version_id in sorted(member_versions):
        by_cluster.setdefault(cluster_index.get(version_id, version_id), []).append(version_id)
    clusters = []
    for cluster_id, members in by_cluster.items():
        rows = []
        for version_id in members:
            version = session.get(SourceVersion, version_id)
            source = session.get(Source, version.source_id) if version else None
            relation = session.scalars(select(SourceRelation).where(
                SourceRelation.to_source_version_id == version_id)).first()
            rows.append({"source_id": (source.id if source else None) or version_id,
                         "source_title": ((source.canonical_title if source else None)
                                          or (version.filename if version else version_id)),
                         "relation": relation.relation_type if relation else None,
                         "status": (relation.status if relation else "UNKNOWN")})
        clusters.append({"cluster_id": cluster_id,
                         "label": f"{len(members)} 个版本同簇"
                                  f"{'（可能同源，权重不按成员数计）' if len(members) > 1 else '（自成独立簇）'}",
                         "members": rows})

    fact_topic = f"{(fact.subject_ref or '').strip()}:{fact.predicate or 'statement'}"
    missing = session.scalars(select(MissingnessState).where(
        MissingnessState.subject_ref.in_([fact_id, fact_topic]))).first()
    run_ids = sorted({c.extraction_run_id for c in
                      (session.get(Claim, cid) for cid in claims_seen) if c and c.extraction_run_id})
    run = session.get(ExtractionRun, run_ids[0]) if run_ids else None

    subject = session.get(Entity, fact.subject_ref) if fact.subject_ref else None
    value = payload.get("value")
    if isinstance(value, dict):
        value = value.get("original_value") or value.get("parsed_value")
    statement = " · ".join([(subject.canonical_label if subject else fact.subject_ref) or "（无主语）",
                            fact.predicate or "（无谓词）"]
                           + ([str(value)] if value not in (None, "") else []))
    return {"fact_candidate_id": fact.id, "id": fact.id,
            "statement": statement + "（由记录字段拼装，非原文句子）",
            "status": fact.status, "confidence": fact.confidence,
            "method_version": fact.method_version,
            # GAP-E4：这里过去是 `updated_at 缺失 ⇒ 回退 created_at`，而 fact_candidates
            # 根本没有 updated_at 列，于是每条事实都被贴上"重算于建库时刻"——一个从未发生过的
            # 计算事件（UI 印「重算于」）。RC0 判定为伪造过程出处，故：**没有真实重算时刻就是 null**，
            # 任何把 created_at（或 method_version / ResearchRun 时间）当重算时间的写法都不许回来。
            "last_recalculated_at": (fact.updated_at.isoformat()
                                     if getattr(fact, "updated_at", None) else None),
            "supporting_evidence": supporting[:40], "contradicting_evidence": contradicting[:40],
            "counterevidence_refs": contradicting[:40],
            "falsification_notes": [
                "推翻条件（系统声明，不是史料句子）：同一 topic 上出现另一独立见证记录不同的值/日期/身份。",
                f"当前 raw={payload.get('raw_claim_count')}、independent="
                f"{payload.get('independent_cluster_count')}；两者不等即说明有同源重复被计入。"],
            "alternative_explanations": [],
            "claims": list(claims_seen.values())[:60],
            "independent_clusters": clusters,
            # 公开这一页的证据是怎么来的：直接行 or 事实自己声明的位置。缺了它，
            # "0 条"与"40 条"在读者眼里就没有区别。
            "evidence_aggregation": aggregation,
            "raw_source_count": int(payload.get("raw_claim_count") or 0),
            "independent_cluster_count": int(payload.get("independent_cluster_count") or 0),
            "hearsay_only": bool(payload.get("hearsay_only")),
            "missingness": missing.status if missing else None,
            "conflict_groups": payload.get("conflict_group_ids") or [],
            "provenance": {"provider": run.provider_id if run else None,
                           "model_name": run.model_id if run else None,
                           "model_version": run.extraction_schema_version if run else None,
                           "prompt_version": run.prompt_version if run else None,
                           "rule_version": run.rule_version if run else None,
                           "extraction_run_id": run.id if run else None,
                           "created_at": run.created_at.isoformat() if run and run.created_at else None,
                           "derived": True,
                           "note": None if run else "该 FactCandidate 没有可回指的 ExtractionRun 行"},
            "banner": "FactCandidate 是重建出的历史状态候选，不是来源原文",
            "fact": {"id": fact.id, "subject": fact.subject_ref, "predicate": fact.predicate,
                     "object": payload, "status": fact.status, "confidence": fact.confidence,
                     "method_version": fact.method_version}}


# ------------------------------------------------------------------------ evidence
@router.get("/evidence/{evidence_id}")
def evidence_detail(evidence_id: str, session: Session = Depends(get_session)):
    """One Evidence row plus every reference it carries, each resolved or declared missing.

    An evidence row stores ids, not joined rows, so the honest read is: resolve each id
    against its table and report the ones that do not resolve. A card that points at
    nothing would let the UI show evidence the database does not have.
    """
    item = session.get(Evidence, evidence_id)
    if item is None:
        raise HTTPException(404, detail={"code": "EVIDENCE_NOT_FOUND"})

    from hcis.api.views import evidence_ref
    from hcis.domain.models import Source, SourceRelation, SourceVersion

    claim = session.get(Claim, item.claim_id) if item.claim_id else None
    observation = session.get(Observation, item.observation_id) if item.observation_id else None
    fact = session.get(FactCandidate, item.fact_candidate_id) if item.fact_candidate_id else None
    relation = (session.get(SourceRelation, item.source_relation_id)
                if item.source_relation_id else None)

    origin_kind, origin_id, location_id, unresolved = None, None, None, None
    quote = None
    if item.claim_id:
        origin_kind, origin_id = "CLAIM", item.claim_id
        if claim is None:
            unresolved = "CLAIM_ROW_MISSING"
        else:
            location_id = claim.source_location_id
            quote = (claim.object_json or {}).get("quote")
            unresolved = None if location_id else "CLAIM_HAS_NO_SOURCE_LOCATION"
    elif item.observation_id:
        origin_kind, origin_id = "OBSERVATION", item.observation_id
        if observation is None:
            unresolved = "OBSERVATION_ROW_MISSING"
        else:
            location_id = observation.source_location_id
            quote = str(observation.original_value_json or "")
            unresolved = None if location_id else "OBSERVATION_HAS_NO_SOURCE_LOCATION"
    else:
        unresolved = "EVIDENCE_NAMES_NO_CLAIM_OR_OBSERVATION"

    location = session.get(SourceLocation, location_id) if location_id else None
    if location_id and location is None:
        unresolved = "SOURCE_LOCATION_ROW_MISSING"
    ref = None
    if location is not None:
        ref = evidence_ref(session, location, evidence_id=item.id, relation=item.evidence_type,
                           original_text=quote, confidence=item.confidence or 0.0)
        if ref is None:
            unresolved = "SOURCE_LOCATION_HAS_NO_VERSION"

    version_id = location.source_version_id if (location is not None and ref is not None) else None

    return {"evidence": {"id": item.id, "evidence_type": item.evidence_type,
                         "confidence": item.confidence, "claim_id": item.claim_id,
                         "observation_id": item.observation_id,
                         "fact_candidate_id": item.fact_candidate_id,
                         "source_relation_id": item.source_relation_id,
                         "created_at": item.created_at.isoformat() if item.created_at else None},
            "origin": {"kind": origin_kind, "id": origin_id, "source_location_id": location_id,
                       "unresolved_reason": unresolved},
            "source": ref,
            "links": {"claim_resolved": claim is not None,
                      "observation_resolved": observation is not None,
                      "fact_candidate_resolved": fact is not None,
                      "source_relation_resolved": relation is not None},
            "fact_candidate": None if fact is None else {
                "id": fact.id, "subject": fact.subject_ref, "predicate": fact.predicate,
                "status": fact.status, "confidence": fact.confidence},
            "source_relation": None if relation is None else {
                "id": relation.id, "relation_type": relation.relation_type,
                "status": relation.status, "confidence": relation.confidence,
                "from_source_version_id": relation.from_source_version_id,
                "to_source_version_id": relation.to_source_version_id},
            "next_hops": {"source_version": f"/api/sources/{version_id}" if version_id else None,
                          "reader": f"/api/sources/{version_id}/reader" if version_id else None,
                          "location": f"/api/sources/locations/{location_id}" if location_id else None,
                          "fact_candidate": f"/api/fact_candidates/{item.fact_candidate_id}"
                                            if item.fact_candidate_id else None,
                          "claim": f"/api/claims/{item.claim_id}" if item.claim_id else None,
                          "observation": f"/api/datasets/observations/{item.observation_id}"
                                         if item.observation_id else None},
            "source_id": ref["source_id"] if ref else None,
            "banner": "Evidence 是派生行：它记录某个来源在某个位置支持或反对什么，不是新的一层事实"}


# --------------------------------------------------------------- conflicts / variants
@router.get("/conflicts")
def list_conflicts(session: Session = Depends(get_session)):
    rows = session.scalars(select(ConflictGroup)).all()
    return {"conflicts": [{"id": g.id, "topic": g.topic_key, "status": g.status,
                           "member_count": len(g.member_refs or [])} for g in rows]}


@router.get("/conflicts/{conflict_id}")
def conflict_detail(conflict_id: str, session: Session = Depends(get_session)):
    group = session.get(ConflictGroup, conflict_id)
    if group is None:
        raise HTTPException(404, detail={"code": "CONFLICT_NOT_FOUND"})

    from hcis.api.views import attested_evidence_id, evidence_ref, locator_dict, locator_label
    from hcis.services.coverage import CoverageEngine
    from hcis.services.epistemics import value_signature

    cluster_index = CoverageEngine(session).cluster_index()
    collected = []
    for ref in group.member_refs or []:
        claim = session.get(Claim, ref)
        if claim is not None:
            location = session.get(SourceLocation, claim.source_location_id)
            version = session.get(SourceVersion, location.source_version_id) if location else None
            evidence = evidence_ref(session, location,
                                    evidence_id=attested_evidence_id(session, claim_id=claim.id,
                                                                     relation="SUPPORTS"),
                                    relation="SUPPORTS", confidence=claim.confidence)
            if evidence is None:
                continue
            if version is not None:
                evidence["independence_cluster"] = cluster_index.get(version.id, version.id)
            subject = session.get(Entity, claim.subject_ref) if claim.subject_ref else None
            collected.append({
                "ref_id": claim.id, "ref_kind": "CLAIM",
                "label": f"{(subject.canonical_label if subject else claim.subject_ref) or '（无主语）'}"
                         f" · {claim.predicate or '（无谓词）'} · "
                         f"{(claim.object_json or {}).get('quote') or ''}",
                "stance": "NEITHER",
                "signature": value_signature(claim),
                "evidence": evidence,
                "independence_cluster": evidence.get("independence_cluster", "—"),
                "weight_note": "成员来自记录的 claim；侧别只是按已存值分组排序，不代表多数即真。"})
            continue
        observation = session.get(Observation, ref)
        if observation is not None:
            location = session.get(SourceLocation, observation.source_location_id)
            evidence = evidence_ref(session, location,
                                    evidence_id=attested_evidence_id(session,
                                                                     observation_id=observation.id,
                                                                     relation="SUPPORTS"),
                                    relation="SUPPORTS",
                                    original_text=f"{observation.original_value_json}"
                                                  f"{'（' + observation.unit_original + '）' if observation.unit_original else ''}",
                                    confidence=0.0)
            if evidence is None:
                continue
            collected.append({
                "ref_id": observation.id, "ref_kind": "OBSERVATION",
                "label": f"{observation.variable} = {observation.original_value_json}",
                "stance": "NEITHER",
                "signature": f"obs:{observation.id}",
                "evidence": evidence, "independence_cluster": evidence.get("independence_cluster", "—"),
                "weight_note": "结构化读数：与叙述性 claim 不同口径，不能直接相加，也不互相抵消。"})
            continue
        fact = session.get(FactCandidate, ref)
        if fact is not None:
            collected.append({"ref_id": fact.id, "ref_kind": "FACT_CANDIDATE",
                              "label": f"{fact.subject_ref} · {fact.predicate}（{fact.status}）",
                              "stance": "NEITHER", "signature": f"fact:{fact.id}",
                              "evidence": None, "independence_cluster": "—",
                              "weight_note": "这是系统对成立与否的评估对象，不是证据本身。"})

    signatures = {}
    for member in collected:
        signatures[member["signature"]] = signatures.get(member["signature"], 0) + 1
    ordered = sorted(signatures.items(), key=lambda kv: (-kv[1], kv[0]))
    majority = ordered[0][0] if ordered else None
    for member in collected:
        if member["ref_kind"] != "CLAIM":
            member["stance"] = "NEITHER"
        elif member["signature"] == majority:
            member["stance"] = "SUPPORTS"
        else:
            member["stance"] = "CONTRADICTS"
        member.pop("signature", None)

    clusters = {m["independence_cluster"] for m in collected if m["independence_cluster"] not in ("—", None)}
    minority = [{"label": m["label"], "evidence": m["evidence"],
                 "note": "少数读法强制可见：它不会被多数值覆盖，也不会被平均掉。"}
                for m in collected if m["stance"] == "CONTRADICTS"]
    missing = session.scalars(select(MissingnessState).where(
        MissingnessState.subject_ref.in_([group.id, group.topic_key]))).first()

    payload = {"conflict_id": group.id, "topic_key": group.topic_key, "status": group.status,
               "member_count": len(collected), "sides": len(signatures),
               "summary": f"{group.topic_key}：{len(collected)} 条记录、{len(signatures)} 种读法",
               "members": collected,
               "genealogy_note": (f"{len(collected)} 名成员分布在 {len(clusters)} 个独立簇；"
                                  f"同簇意味着可能同源，因此证据权重不按成员数计。"),
               "minority_readings": minority,
               "adjudications": [{"adjudication_id": a.id, "object_ref": a.object_ref,
                                  "decision": a.action, "rationale": a.reason,
                                  "adjudicated_at": a.created_at.isoformat() if a.created_at else "",
                                  "evidence_refs": a.evidence_refs_json or [],
                                  "by": a.actor, "lock_level": a.lock_level}
                                 for a in session.scalars(select(Adjudication).where(
                                     Adjudication.object_ref == group.id)).all()],
               "unresolved_missingness": missing.status if missing else None,
               "display_rule": "side by side; the minority reading is never hidden"}
    # the old nested shape stays readable for existing consumers
    return {**payload,
            "conflict": {"id": group.id, "topic": group.topic_key, "status": group.status},
            "nested_members": [{"kind": m["ref_kind"].lower(), "id": m["ref_id"],
                                "label": m["label"]} for m in collected]}


@router.post("/conflicts/detect")
def detect_conflicts(session: Session = Depends(get_session)):
    return EpistemicService(session).detect_conflicts()


@router.get("/variants")
def list_variants(session: Session = Depends(get_session)):
    groups = session.scalars(select(VariantGroup)).all()
    detector = VariantDetector(session)
    return {"groups": [{"id": g.id, "locus": g.normalized_locus, "status": g.status,
                        "confidence": g.confidence, "detection_method": g.detection_method,
                        "readings": detector.group_display(g.id)} for g in groups]}


@router.get("/variants/{group_id}")
def variant_detail(group_id: str, session: Session = Depends(get_session)):
    return VariantDetector(session).group_display(group_id)


@router.get("/genealogy/{scope}")
def genealogy(scope: str, session: Session = Depends(get_session)):
    return GenealogyService(session).report(scope_key=scope)


@router.get("/independence/clusters")
def clusters(session: Session = Depends(get_session)):
    rows = session.scalars(select(IndependenceCluster)).all()
    return {"clusters": [{"id": c.id, "scope": c.scope_key, "representative": c.representative_version_id,
                          "members": c.member_version_ids, "confidence": c.confidence} for c in rows],
            "note": "raw source count and independent cluster count are both reported everywhere "
                    "evidence strength is shown"}
