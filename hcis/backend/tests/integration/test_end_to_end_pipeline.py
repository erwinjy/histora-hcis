"""End-to-end pipeline integration test.

Runs the whole chain on an isolated workspace: vault -> parse -> text layer ->
segments -> entities -> claims -> evidence -> conflict -> fact -> genealogy ->
variant -> coverage -> research run -> reproducibility diff -> golden regression.
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

NARRATIVE_A = """明季北略卷十四
崇禎二年十一月己巳，虜兵入牆子嶺，京師戒嚴。
聞賊衆十萬，號稱百萬，圍開封城。
或云其已死，未可知也。
袁崇焕殺毛文龙于双岛，疏稱其可斬者九。
史臣曰：崇焕無可赦之罪。
"""

NARRATIVE_B = """崇禎長編卷十二
崇禎二年十一月己巳，虜騎抵京畿，戒嚴。
賊衆三萬，實則不足二萬，圍開封。
袁崇焕誅毛文龙，專殺無赦。
戶部奏陝西大旱，人相食，斗米銀二兩。
"""

STRUCTURED_CSV = """year,place,variable,value,unit,definition,observation_type
1635,陕西,registered_population,3600000,人,户籍登记人口,ADMINISTRATIVE
1635,陕西,tree_ring_index,-1.2,index,树轮干湿代理指标,PROXY
1636,开封,grain_price_silver,2.5,两/石,崇祯年间米价银折算,DIRECT
"""


@pytest.fixture
def workspace_env(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    root = tmp_path / "历史 工作区"
    config_dir.mkdir(parents=True)
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(config_dir))
    monkeypatch.setenv("HCIS_WORKSPACE_ROOT", str(root))
    import hcis.core.db as db
    import hcis.storage.runtime as runtime_module
    runtime_module.reset_runtime()
    db.dispose_for_relocation()
    from hcis.storage.runtime import get_runtime
    get_runtime().initialize(str(root))
    db.init_db()
    yield {"root": root, "db": db}
    db.dispose_for_relocation()
    runtime_module.reset_runtime()


def test_full_narrative_chain(workspace_env):
    from hcis.core.db import session_scope
    from hcis.services.pipeline_facade import start_narrative

    path = workspace_env["root"] / "incoming_a.txt"
    path.write_text(NARRATIVE_A, encoding="utf-8")
    with session_scope() as session:
        from hcis.services.source_vault import SourceVaultService
        vault = SourceVaultService(session, Path(workspace_env["root"]) / "vault")
        imported = vault.ingest(path, source_type="NARRATIVE", language="lzh", title="明季北略測試片段")
        result = start_narrative(session, imported["source_version_id"])
        assert result["status"] in ("SUCCEEDED", "DEGRADED"), result["stages"]
        from hcis.domain.models import Claim, Entity, EntityMention, HistoricalDate, Segment
        counts = {
            "segments": session.query(Segment).count(),
            "entities": session.query(Entity).count(),
            "mentions": session.query(EntityMention).count(),
            "claims": session.query(Claim).count(),
            "dates": session.query(HistoricalDate).count(),
        }
        assert counts["segments"] >= 5, counts
        assert counts["claims"] >= 2, counts
        assert counts["dates"] >= 1, counts
        assert counts["entities"] >= 1, counts

        statuses = {c.epistemic_status for c in session.query(Claim).all()}
        assert "REPORTED" in statuses or "RUMORED" in statuses, statuses
        # the hearsay sentence must never be the source of a VERIFIED fact
        from hcis.domain.models import FactCandidate
        from hcis.core.enums import FactStatus
        for fact in session.query(FactCandidate).all():
            assert fact.status != FactStatus.VERIFIED.value, fact.__dict__


def test_structured_chain_keeps_administrative_semantics(workspace_env):
    from hcis.core.db import session_scope
    from hcis.services.pipeline_facade import start_structured
    from hcis.services.source_vault import SourceVaultService

    path = workspace_env["root"] / "population.csv"
    path.write_text(STRUCTURED_CSV, encoding="utf-8")
    with session_scope() as session:
        vault = SourceVaultService(session, Path(workspace_env["root"]) / "vault")
        imported = vault.ingest(path, source_type="STRUCTURED_DATASET", language="zh")
        result = start_structured(session, imported["source_version_id"])
        assert result["status"] in ("SUCCEEDED", "DEGRADED"), result["stages"]
        from hcis.domain.models import Observation, SourceLocation
        rows = session.query(Observation).all()
        assert len(rows) >= 3, [r.variable for r in rows]
        types = {r.variable: r.observation_type for r in rows}
        assert types.get("registered_population") == "ADMINISTRATIVE", types
        assert types.get("tree_ring_index") == "PROXY", types
        # every observation resolves back to a concrete sheet/row/column/cell
        for row in rows:
            location = session.get(SourceLocation, row.source_location_id)
            assert location.sheet and location.row is not None and location.column is not None
            assert location.cell, location.__dict__
        from hcis.domain.models_ext import ProxyInterpretation
        assert session.query(ProxyInterpretation).count() >= 1


def test_genealogy_prevents_dependence_inflation(workspace_env):
    from hcis.core.db import session_scope
    from hcis.services.pipeline_facade import start_narrative
    from hcis.services.source_vault import SourceVaultService

    root = Path(workspace_env["root"])
    with session_scope() as session:
        vault = SourceVaultService(session, root / "vault")
        a = root / "a.txt"; a.write_text(NARRATIVE_A, encoding="utf-8")
        # a hand-copied reprint differs in a character or two; byte-identical
        # files would be deduplicated into one version, which is correct
        reprint = NARRATIVE_A.replace("聞賊衆十萬", "聞賊衆拾萬").replace("史臣曰", "史臣曰：")
        b = root / "b.txt"; b.write_text(reprint, encoding="utf-8")
        id_a = vault.ingest(a, title="明季北略")["source_version_id"]
        imported_b = vault.ingest(b, title="明季北略重抄本")
        id_b = imported_b["source_version_id"]
        assert imported_b["deduplicated"] is False
        assert id_a != id_b
        result = start_narrative(session, id_a, stages=["PARSE", "SEGMENT", "GENEALOGY"])
        assert result["status"] in ("SUCCEEDED", "DEGRADED"), result["stages"]
        # analyze over both versions, as the cross-source stage does in practice
        start_narrative(session, id_b, stages=["PARSE", "SEGMENT", "GENEALOGY"])
        from hcis.domain.models import SourceRelation
        relations = session.query(SourceRelation).all()
        assert len(relations) >= 1, [(r.relation_type, r.status) for r in relations]
        assert all(r.relation_type in {"COPIES", "DERIVES_FROM", "REPRINTS", "POSSIBLY_DEPENDS_ON",
                                       "CITES", "EDITS", "ABRIDGES", "TRANSLATES"}
                   for r in relations)
        from hcis.services.genealogy import GenealogyService
        report = GenealogyService(session).report()
        assert report["raw_source_count"] >= 2, report
        # a copy must not create a second independent witness
        assert report["independent_cluster_count"] < report["raw_source_count"], report


def test_research_run_diff_explains_change(workspace_env):
    from hcis.core.db import session_scope
    from hcis.services.pipeline_facade import start_narrative
    from hcis.services.research_run import ResearchRunService
    from hcis.services.source_vault import SourceVaultService

    root = Path(workspace_env["root"])
    with session_scope() as session:
        vault = SourceVaultService(session, root / "vault")
        a = root / "a.txt"; a.write_text(NARRATIVE_A, encoding="utf-8")
        imported = vault.ingest(a, title="明季北略")
        start_narrative(session, imported["source_version_id"])
        service = ResearchRunService(session)
        run_one = service.record_run(query="崇祯二年京师戒嚴")
        assert run_one["claim_set_hash"] and run_one["evidence_set_hash"]

        b = root / "b.txt"; b.write_text(NARRATIVE_B, encoding="utf-8")
        imported_b = vault.ingest(b, title="崇禎長編")
        start_narrative(session, imported_b["source_version_id"])
        run_two = service.record_run(query="崇祯二年京师戒嚴")

        diff = service.diff(run_one["research_run_id"], run_two["research_run_id"])
        assert diff["added_sources"], diff
        assert diff["changed_claims"], diff
        assert diff["explanation"], diff
        assert any("source set changed" in line for line in diff["explanation"]), diff["explanation"]


def test_golden_regression_runs_and_gates(workspace_env):
    from hcis.core.db import session_scope
    from hcis.services.golden import GoldenService

    with session_scope() as session:
        service = GoldenService(session)
        seeded = service.seed_from_fixtures()
        assert seeded["total"] >= 2, seeded
        result = service.run_regression(component="hcis-core-rules", to_version="rules-rc0-1")
        assert result["metrics"]["total"] == seeded["total"]
        assert result["metrics"]["hallucinated_locator_count"] == 0, result["metrics"]
        assert result["promotion"]["decision"] in ("CANDIDATE_APPROVED", "BLOCKED_PENDING_REVIEW")
        history = service.history("hcis-core-rules")
        assert history and history[0]["to"] == "rules-rc0-1"


def test_coverage_certainty_and_gaps(workspace_env):
    from hcis.core.db import session_scope
    from hcis.services.coverage import CoverageEngine
    from hcis.services.pipeline_facade import start_narrative
    from hcis.services.source_vault import SourceVaultService

    root = Path(workspace_env["root"])
    with session_scope() as session:
        vault = SourceVaultService(session, root / "vault")
        a = root / "a.txt"; a.write_text(NARRATIVE_A, encoding="utf-8")
        imported = vault.ingest(a, title="明季北略")
        start_narrative(session, imported["source_version_id"])
        outcome = CoverageEngine(session).compute(scope_key="SMOKE")
        assert outcome["cells"] >= 1, outcome
        certainty = CoverageEngine(session).certainty_factor(scope_key="SMOKE")
        assert 0.0 < certainty["factor"] <= 1.0, certainty
        assert outcome["gaps_created"] >= 1, outcome


def test_storage_unavailable_blocks_writes(tmp_path, monkeypatch):
    import hcis.core.db as dbx
    dbx.dispose_for_relocation()
    from hcis.storage.runtime import StorageRuntime
    from hcis.storage.workspace import StorageUnavailableError

    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(config_dir))
    monkeypatch.delenv("HCIS_WORKSPACE_ROOT", raising=False)
    root = tmp_path / "ws 中文"
    runtime = StorageRuntime({"first_run_complete": False, "workspace_root": None,
                              "components": {}, "workspace_id": None})
    runtime.config  # explicit pointer config, not the process singleton
    res = runtime.initialize(str(root))
    from hcis.core.db import init_db
    info = init_db()
    database = Path(info["database"])
    from hcis.core.db import dispose_for_relocation
    dispose_for_relocation()
    database.rename(str(database) + ".gone")
    lost = StorageRuntime(json.loads((config_dir / "app.json").read_text(encoding="utf-8")))
    with pytest.raises(StorageUnavailableError):
        lost.require()
    assert not database.exists(), "a lost database must never be silently recreated"


def test_entity_detail_payload_carries_every_field_the_page_reads(workspace_env):
    """The Entity Page renders 11 blocks; a missing key is a blank screen or a crash.

    This page had only ever been opened against fixtures: the real API returned
    ``entity.id``/``mentions[].id`` while the screen read ``entity_id``, ``evidence``,
    ``timeline``, ``unresolved_candidates`` — so ``.length`` on undefined threw. The
    assertion below walks the same key list the component walks.
    """
    from hcis.core.db import session_scope
    from hcis.services.entity_resolution import EntityResolutionService
    from hcis.services.pipeline_facade import start_narrative
    from hcis.services.source_vault import SourceVaultService

    path = workspace_env["root"] / "incoming_entity.txt"
    path.write_text(NARRATIVE_A, encoding="utf-8")
    with session_scope() as session:
        vault = SourceVaultService(session, Path(workspace_env["root"]) / "vault")
        imported = vault.ingest(path, source_type="NARRATIVE", language="lzh", title="明季北略 entity")
        start_narrative(session, imported["source_version_id"])

        from hcis.domain.models import Entity
        entity = session.query(Entity).order_by(Entity.id).first()
        assert entity is not None
        view = EntityResolutionService(session).entity_view(entity.id)

        for key in ("entity", "aliases", "mentions", "claims", "events", "timeline",
                    "unresolved_candidates", "independent_clusters", "provenance", "evidence",
                    "source_count_raw", "source_count_independent", "merge_split_audit"):
            assert key in view, f"entity_view is missing {key}: {sorted(view)}"

        ent = view["entity"]
        for key in ("entity_id", "entity_type", "canonical_label", "status", "confidence",
                    "valid_time_start", "valid_time_end", "canonical_entity_id"):
            assert key in ent, ent

        assert view["mentions"], view
        mention = view["mentions"][0]
        for key in ("mention_id", "surface", "confidence", "locator", "locator_label", "evidence"):
            assert key in mention, mention
        # an evidence card that points at nothing would display a quotation the DB lacks
        assert mention["evidence"] is not None
        for key in ("source_title", "version_id", "locator", "locator_label", "original_text",
                    "layer_id", "relation"):
            assert key in mention["evidence"], mention["evidence"]

        for claim in view["claims"]:
            assert {"claim_id", "text", "epistemic_status", "evidence",
                    "confidence", "source_title", "locator_label"} <= set(claim), claim
            assert claim["text"], claim
            # the claims table renders confidence / source_title / locator_label directly
            assert isinstance(claim["confidence"], float), claim
            assert claim["source_title"], claim
            assert claim["locator_label"], claim

        # React keys must come from a real row id; an EntityMention is not an Evidence row,
        # so its evidence card legitimately has no evidence_id. Uniqueness is therefore
        # asserted on mention_id, and evidence_id is asserted to be null or a bare row id
        # (a constructed "ev-mention:…" id used to satisfy the old check while being a
        # dead deep link — that is fabrication, not identity).
        mention_ids = [r["mention_id"] for r in view["mentions"]]
        assert len(mention_ids) == len(set(mention_ids)), "重复的 mention id 会让界面隐藏行"
        for row in view["mentions"]:
            if row["evidence"]:
                evidence_id = row["evidence"]["evidence_id"]
                assert evidence_id is None or ":" not in evidence_id, row["evidence"]

        for alias in view["aliases"]:
            assert {"alias_id", "label", "alias_type"} <= set(alias), alias

        for item in view["timeline"]:
            assert {"item_id", "kind", "label", "original_time", "time_status", "ref_id"} <= set(item), item
            # a rule-derived date is INFERRED here; nothing may self-promote to CONFIRMED
            assert item["time_status"] in ("INFERRED", "UNKNOWN", "DISPUTED"), item
        assert view["timeline"], "the narrative carries 崇禎二年十一月己巳, so a date must surface"

        for cluster in view["independent_clusters"]:
            assert {"cluster_id", "label", "members"} <= set(cluster), cluster
            for member in cluster["members"]:
                assert {"source_id", "source_title", "relation", "status"} <= set(member), member

        assert view["provenance"]["derived"] is True
        assert "note" in view["provenance"] or view["provenance"]["extraction_run_id"], view["provenance"]


def test_entities_list_returns_the_flat_rows_the_screen_renders(workspace_env):
    """GET /api/entities used to return ``{id,label,mentions:int}`` while the list page
    read ``e.entity.entity_id`` and ``e.mentions.length`` — it could only ever render
    fixtures. Both spellings plus both counts are asserted here over HTTP."""
    from fastapi import FastAPI
    from hcis.api.routes import knowledge as knowledge_routes
    from hcis.core.db import session_scope
    from hcis.services.pipeline_facade import start_narrative
    from hcis.services.source_vault import SourceVaultService

    path = workspace_env["root"] / "incoming_list.txt"
    path.write_text(NARRATIVE_A, encoding="utf-8")
    with session_scope() as session:
        vault = SourceVaultService(session, Path(workspace_env["root"]) / "vault")
        imported = vault.ingest(path, source_type="NARRATIVE", language="lzh", title="明季北略 list")
        start_narrative(session, imported["source_version_id"])

    app = FastAPI()
    app.include_router(knowledge_routes.router)
    from hcis.api.deps import get_session
    from fastapi.testclient import TestClient

    def _sessions():
        with session_scope() as s:
            yield s

    app.dependency_overrides[get_session] = _sessions
    with TestClient(app) as client:
        payload = client.get("/api/entities").json()
        assert payload["entities"], payload
        row = payload["entities"][0]
        for key in ("entity_id", "entity_type", "canonical_label", "status", "confidence",
                    "mentions", "claims", "source_count_raw", "source_count_independent"):
            assert key in row, row
        assert isinstance(row["mentions"], int) and isinstance(row["claims"], int), row
        assert row["source_count_raw"] >= 1, row
        assert row["source_count_independent"] >= 1, row
        assert row["source_count_independent"] <= row["source_count_raw"], row
        filtered = client.get("/api/entities", params={"entity_type": row["entity_type"]}).json()
        assert filtered["entities"], filtered
        assert all(e["entity_type"] == row["entity_type"] for e in filtered["entities"])
        by_label = client.get("/api/entities", params={"query": row["canonical_label"]}).json()
        assert any(e["entity_id"] == row["entity_id"] for e in by_label["entities"]), by_label


def test_claim_detail_answers_the_flat_contract_the_page_renders(workspace_env):
    """``ClaimDetail.tsx`` reads ``c.confidence`` / ``c.locator`` / ``c.supporting``.

    The route used to return a nested ``{claim, source, location}`` envelope, so the
    screen threw ``Cannot read properties of undefined (reading 'toFixed')`` on every
    real claim; it also carried a canned ``source.exact`` sentence that no source wrote.
    """
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from hcis.api.deps import get_session
    from hcis.api.routes import knowledge as knowledge_routes
    from hcis.core.db import session_scope
    from hcis.domain.models import Claim
    from hcis.services.pipeline_facade import start_narrative
    from hcis.services.source_vault import SourceVaultService

    path = workspace_env["root"] / "incoming_claim.txt"
    path.write_text(NARRATIVE_A, encoding="utf-8")
    with session_scope() as session:
        vault = SourceVaultService(session, Path(workspace_env["root"]) / "vault")
        imported = vault.ingest(path, source_type="NARRATIVE", language="lzh", title="明季北略 claim")
        start_narrative(session, imported["source_version_id"])
        claim_id = session.query(Claim).order_by(Claim.id).first().id

    app = FastAPI()
    app.include_router(knowledge_routes.router)

    def _sessions():
        with session_scope() as s:
            yield s

    app.dependency_overrides[get_session] = _sessions
    with TestClient(app) as client:
        body = client.get(f"/api/claims/{claim_id}").json()

    for key in ("claim_id", "text", "epistemic_status", "subject_ref", "subject_label",
                "predicate", "object_json", "confidence", "source_location_id", "locator",
                "locator_label", "quote", "original_language", "source_id", "source_title",
                "version_id", "edition", "privacy_class", "criticism", "supporting",
                "contradicting", "related_fact_candidates", "conflicts", "variants",
                "provenance"):
        assert key in body, f"claim detail is missing {key}: {sorted(body)[:20]}"
    assert isinstance(body["confidence"], float), body["confidence"]
    assert body["quote"], "the quote must be the recorded original sentence"
    # differential against the authoritative input text, not a guess at which claim sorts first
    assert body["quote"] in NARRATIVE_A, body["quote"][:80]
    # no canned prose may masquerade as the source's own statement
    assert "某来源声称某件事" not in str(body)
    assert body["criticism"]["authenticity_status"], body["criticism"]
    assert isinstance(body["supporting"], list) and isinstance(body["contradicting"], list)
    for ref in body["supporting"]:
        assert {"evidence_id", "source_title", "locator", "locator_label",
                "original_text", "relation"} <= set(ref), ref
    for fact in body["related_fact_candidates"]:
        assert {"fact_candidate_id", "statement", "status", "confidence",
                "raw_source_count", "independent_cluster_count"} <= set(fact), fact
    assert body["provenance"]["derived"] is True


def _http_client(session_factory):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from hcis.api.deps import get_session
    from hcis.api.routes import knowledge as knowledge_routes

    app = FastAPI()
    app.include_router(knowledge_routes.router)

    def _sessions():
        with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = _sessions
    return TestClient(app)


def test_event_and_conflict_detail_answer_their_page_contracts(workspace_env):
    """Same defect class as the claim page: the routes returned nested envelopes the
    detail screens never read, so ``undefined.length`` threw on every real row."""
    from hcis.core.db import session_scope
    from hcis.domain.models import Claim, ConflictGroup, EventCandidate
    from hcis.services.pipeline_facade import start_narrative
    from hcis.services.source_vault import SourceVaultService

    path = workspace_env["root"] / "incoming_event.txt"
    path.write_text(NARRATIVE_A + NARRATIVE_B, encoding="utf-8")
    with session_scope() as session:
        vault = SourceVaultService(session, Path(workspace_env["root"]) / "vault")
        imported = vault.ingest(path, source_type="NARRATIVE", language="lzh", title="明季北略 event")
        start_narrative(session, imported["source_version_id"])
        event_id = session.query(EventCandidate).order_by(EventCandidate.id).first().id
        conflict_id = session.query(ConflictGroup).order_by(ConflictGroup.id).first().id
        claim_id = session.query(Claim).order_by(Claim.id).first().id

    with _http_client(session_scope) as client:
        listed = client.get("/api/events").json()["events"]
        assert listed, "the run produced no event candidates"
        row = listed[0]
        for key in ("event_id", "label", "event_type", "time_start", "time_end", "status"):
            assert key in row, row
        ids = [e["event_id"] for e in listed]
        assert len(ids) == len(set(ids)), "duplicate list keys make React drop rows"

        detail = client.get(f"/api/events/{event_id}").json()
        for key in ("event", "time_range", "places", "actors", "claims", "supporting_evidence",
                    "contradicting_evidence", "unresolved_issues", "conflicts", "variants"):
            assert key in detail, f"event detail missing {key}: {sorted(detail)}"
        for key in ("event_id", "label", "event_type", "time_start", "time_end", "status", "provenance"):
            assert key in detail["event"], detail["event"]
        for actor in detail["actors"]:
            assert {"entity_id", "label", "role", "confidence"} <= set(actor), actor
        for item in detail["time_range"]:
            assert {"date_id", "original_expression", "normalized_start",
                    "normalized_end", "status"} <= set(item), item
        for item in detail["claims"]:
            assert {"claim_id", "text", "epistemic_status", "confidence",
                    "locator_label", "source_title", "version_id"} <= set(item), item
        assert isinstance(detail["unresolved_issues"], list)

        conflict = client.get(f"/api/conflicts/{conflict_id}").json()
        for key in ("conflict_id", "topic_key", "status", "member_count", "sides", "summary",
                    "members", "genealogy_note", "minority_readings", "adjudications",
                    "unresolved_missingness"):
            assert key in conflict, f"conflict detail missing {key}: {sorted(conflict)}"
        assert conflict["members"], conflict
        stances = {m["stance"] for m in conflict["members"]}
        assert stances <= {"SUPPORTS", "CONTRADICTS", "NEITHER"}, stances
        assert "SUPPORTS" in stances and "CONTRADICTS" in stances, (
            "a conflict group by construction holds disagreeing values; one-sided output "
            "would hide the minority reading")
        for member in conflict["members"]:
            assert {"ref_id", "ref_kind", "label", "stance", "independence_cluster",
                    "weight_note"} <= set(member), member
        assert "独立簇" in conflict["genealogy_note"], conflict["genealogy_note"]
        assert isinstance(conflict["adjudications"], list)

        claim = client.get(f"/api/claims/{claim_id}").json()
        # pick a claim that really is linked to a fact candidate (an arbitrary claim need
        # not have been aggregated into one, and asserting that would be fiction)
        from sqlalchemy import select as _select
        from hcis.domain.models import Evidence as _Ev, FactCandidate as _Fc
        with session_scope() as s:
            linked = s.execute(_select(_Ev.claim_id, _Ev.fact_candidate_id)
                               .where(_Ev.fact_candidate_id.is_not(None))).first()
        assert linked is not None, "the run produced no claim->fact evidence edge at all"
        linked_claim = client.get(f"/api/claims/{linked[0]}").json()
        assert any(f["fact_candidate_id"] == linked[1] for f in linked_claim["related_fact_candidates"]), (
            f"the recorded Evidence edge is not answered by the API: {linked_claim['related_fact_candidates']}")
        for fact in claim["related_fact_candidates"]:
            assert "某来源声称某件事" not in fact["statement"], fact

        from hcis.domain.models import FactCandidate
        with session_scope() as s:
            fact_id = s.query(FactCandidate).order_by(FactCandidate.id).first().id
        fact_view = client.get(f"/api/fact_candidates/{fact_id}").json()
        for key in ("fact_candidate_id", "statement", "status", "confidence", "method_version",
                    "last_recalculated_at", "supporting_evidence", "contradicting_evidence",
                    "independent_clusters", "raw_source_count", "missingness",
                    "counterevidence_refs", "falsification_notes", "alternative_explanations",
                    "claims", "provenance"):
            assert key in fact_view, f"fact detail missing {key}: {sorted(fact_view)}"
        assert isinstance(fact_view["confidence"], float), fact_view["confidence"]
        assert isinstance(fact_view["raw_source_count"], int), fact_view["raw_source_count"]
        assert fact_view["statement"] and "拼装" in fact_view["statement"], fact_view["statement"]
        for ref in fact_view["supporting_evidence"]:
            assert {"evidence_id", "source_title", "locator", "locator_label",
                    "original_text", "relation", "independence_cluster"} <= set(ref), ref
        for cluster in fact_view["independent_clusters"]:
            assert {"cluster_id", "label", "members"} <= set(cluster), cluster
            for member in cluster["members"]:
                assert {"source_id", "source_title", "relation", "status"} <= set(member), member
        # reserved V2 hook: no producer exists, so the honest answer is an empty list
        assert fact_view["alternative_explanations"] == [], fact_view["alternative_explanations"]
        assert any("推翻条件" in n for n in fact_view["falsification_notes"]), fact_view
