"""Developer probe: run the whole narrative pipeline on two sample texts and print counts.

The sample text here is authored for smoke-testing the code path. It is NOT part
of the real-corpus evidence; see scripts/real_corpus_run.py for that.
"""
import os
import shutil
import sys
from pathlib import Path

BASE = Path("D:/Project/历史知识库/hcis/.scratch") / "probe"
if BASE.exists():
    shutil.rmtree(BASE, ignore_errors=True)
CFG = BASE / "cfg"
CFG.mkdir(parents=True)
os.environ["HCIS_APP_CONFIG_DIR"] = str(CFG)

sys.path.insert(0, "backend")
from hcis.storage.runtime import get_runtime          # noqa: E402
from hcis.core.db import init_db, session_scope       # noqa: E402

ROOT = str(BASE / "ws 中文")
get_runtime().initialize(ROOT)
init_db()

from hcis.services.source_vault import SourceVaultService   # noqa: E402
from hcis.services.pipeline_facade import start_narrative, start_structured  # noqa: E402

A = ("明季北略卷十四\n"
     "崇禎二年十一月己巳，虜兵入牆子嶺，京師戒嚴。\n"
     "聞賊衆十萬，號稱百萬，圍開封城。\n"
     "或云其已死，未可知也。\n"
     "袁崇焕殺毛文龙于双岛，疏稱其可斬者九。\n"
     "史臣曰：崇焕無可赦之罪。\n")
B = ("崇禎長編卷十二\n"
     "崇禎二年十一月己巳，虜騎抵京畿，戒嚴。\n"
     "賊衆三萬，實則不足二萬，圍開封。\n"
     "袁崇焕誅毛文龙，專殺無赦。\n")
CSV = ("year,place,variable,value,unit,definition,observation_type\n"
       "1635,陕西,registered_population,3600000,人,户籍登记人口,ADMINISTRATIVE\n"
       "1635,陕西,tree_ring_index,-1.2,index,树轮干湿代理指标,PROXY\n"
       "1636,开封,grain_price_silver,2.5,两/石,崇祯年间米价银折算,DIRECT\n")
(BASE / "a.txt").write_text(A, encoding="utf-8")
(BASE / "b.txt").write_text(B, encoding="utf-8")
(BASE / "series.csv").write_text(CSV, encoding="utf-8")

with session_scope() as s:
    vault = SourceVaultService(s, BASE / "vault")
    ia = vault.ingest(BASE / "a.txt", title="明季北略")
    ib = vault.ingest(BASE / "b.txt", title="崇禎長編")
    ic = vault.ingest(BASE / "series.csv", title="陝西－開封量化片段")
    ra = start_narrative(s, ia["source_version_id"])
    rb = start_narrative(s, ib["source_version_id"])
    rc = start_structured(s, ic["source_version_id"])
    print("A:", ra["status"], "degraded", ra["degraded"], "failed", ra["failed"])
    print("B:", rb["status"], "degraded", rb["degraded"], "failed", rb["failed"])
    print("C(structured):", rc["status"], "degraded", rc["degraded"], "failed", rc["failed"])
    for label, res in (("A", ra), ("B", rb), ("C", rc)):
        for stage, out in res["stages"].items():
            if isinstance(out, dict) and out.get("status") == "FAILED":
                print(f"  FAILED {label}/{stage}: {str(out)[:160]}")

    from hcis.domain.models import (Claim, ConflictGroup, Entity, EntityMention, Evidence,
                                    EventCandidate, FactCandidate, HistoricalDate, Observation,
                                    Segment, SourceRelation, TextualVariant, TextLayer)
    print("counts:", {m.__name__: s.query(m).count() for m in
                       (Segment, TextLayer, Entity, EntityMention, EventCandidate, Claim,
                        HistoricalDate, Observation, Evidence, FactCandidate, ConflictGroup,
                        SourceRelation, TextualVariant)})
    print("claim statuses:", sorted({c.epistemic_status for c in s.query(Claim).all()}))
    print("facts:", [(f.subject_ref, f.predicate, f.status,
                      (f.object_json or {}).get("independent_cluster_count"),
                      (f.object_json or {}).get("raw_claim_count"))
                     for f in s.query(FactCandidate).all()][:8])
    print("relations:", [(r.relation_type, r.status, round(r.confidence, 3))
                         for r in s.query(SourceRelation).all()][:5])
    print("variants:", [(v.variant_type, v.variant_text[:14]) for v in s.query(TextualVariant).all()][:6])
    print("observations:", [(o.variable, o.observation_type, o.original_value_json.get("raw"),
                             o.unit_original, o.time_start, o.place_ref)
                            for o in s.query(Observation).all()])

    from hcis.derived import fts
    from hcis.core.db import get_engine
    print("fts:", fts.rebuild(get_engine()), "| hits 開封:",
          len(fts.search(get_engine(), "開封", limit=5)["hits"]))
    from hcis.services.coverage import CoverageEngine
    engine = CoverageEngine(s)
    print("coverage cells:", engine.compute(scope_key="P")["cells"],
          "| certainty:", engine.certainty_factor(scope_key="P"))
    from hcis.services.memory import MemoryBuilder
    print("memory:", MemoryBuilder(s).build()["written"])
    from hcis.services.golden import GoldenService
    golden = GoldenService(s)
    print("golden seed:", golden.seed_from_fixtures())
    result = golden.run_regression(component="hcis-core-rules", to_version="rules-rc0-1")
    print("regression:", result["metrics"], "| per-task:", result["per_task"])
    print("promotion:", result["promotion"])
    from hcis.services.research_run import ResearchRunService
    runs = ResearchRunService(s)
    one = runs.record_run(query="崇祯二年京師戒嚴")
    print("run one:", {k: v[:12] if isinstance(v, str) else v for k, v in one.items()})
    from hcis.services.pipeline_facade import start_narrative as sn
    sn(s, ib["source_version_id"])
    two = runs.record_run(query="崇祯二年京師戒嚴")
    diff = runs.diff(one["research_run_id"], two["research_run_id"])
    print("diff keys:", list(diff), "| explanation:", diff["explanation"])
    from hcis.derived.graph_fallback import RelationalGraphProjection
    print("graph:", RelationalGraphProjection(s).rebuild())
