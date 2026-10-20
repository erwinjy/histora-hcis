"""§4 Gap 台账对账：逐条量一遍当前真实行为，再落 CURRENT_GAP_STATUS.json。

规矩：
* 一条 Gap 的 current_status 必须带**本次运行量到的证据**（HTTP 状态、响应键、
  文件或行号存在性），不许把报告里的旧描述抄过来当结论。
* 状态词表封闭：FIXED / PARTIALLY_FIXED / NOT_IMPLEMENTED / BLOCKED_CONTRACT /
  BLOCKED_EXTERNAL / DEFERRED_RC1。
* 禁止删除 Gap：报告里出现过的每一条都必须出现在输出里，哪怕它已经修好。
* 需要改 Level A（domain/models.py、core/enums.py、6 个 contracts.py、
  workers/job_state.py、5 个验收测试）的一律 BLOCKED_CONTRACT 或 DEFERRED_RC1。

用法：python scripts/phase_e_gap_reconcile.py [backend_origin]
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                                   # histora-instrument
PROJECT = ROOT.parent                                # 历史知识库
BACKEND = PROJECT / "hcis" / "backend"
ORIGIN = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"
STATUSES = {"FIXED", "PARTIALLY_FIXED", "NOT_IMPLEMENTED", "BLOCKED_CONTRACT",
            "BLOCKED_EXTERNAL", "DEFERRED_RC1"}


def http(path: str, timeout: float = 25.0) -> tuple[int | None, object, float]:
    """返回 (状态码, 解析后的 JSON 或原始文本前缀, 耗时)。连不上返回 (None, ...)。"""
    started = datetime.now(timezone.utc)
    try:
        with urllib.request.urlopen(ORIGIN + path, timeout=timeout) as r:
            raw = r.read(400_000).decode("utf-8", "replace")
            elapsed = (datetime.now(timezone.utc) - started).total_seconds()
            try:
                return r.status, json.loads(raw), elapsed
            except json.JSONDecodeError:
                return r.status, raw[:200], elapsed
    except urllib.error.HTTPError as exc:
        body = exc.read(4000).decode("utf-8", "replace")
        elapsed = (datetime.now(timezone.utc) - started).total_seconds()
        try:
            return exc.code, json.loads(body), elapsed
        except json.JSONDecodeError:
            return exc.code, body[:200], elapsed
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {str(exc)[:120]}", 0.0


def keys_of(payload) -> list[str]:
    if isinstance(payload, dict):
        return sorted(payload)[:14]
    if isinstance(payload, list) and payload and isinstance(payload[0], dict):
        return sorted(payload[0])[:14]
    return []


def first_id(payload, *candidates) -> str | None:
    """从响应里取一个真实 id（按候选键顺序），取不到就 None —— 不编。"""
    if not isinstance(payload, dict):
        return None
    for key in candidates:
        rows = payload.get(key)
        if isinstance(rows, list) and rows:
            row = rows[0]
            for k in ("id", "entity_id", "claim_id", "fact_id", "source_version_id",
                      "cell_id", "job_id", "question_id", "run_id", "group_id"):
                if isinstance(row, dict) and row.get(k):
                    return str(row[k])
    return None


def file_has(rel: str, pattern: str) -> tuple[bool, str]:
    """在真实源码里量一个事实，返回 (命中, 证据串)。"""
    path = BACKEND / rel
    if not path.is_file():
        return False, f"{rel} 不存在"
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if re.search(pattern, line):
            return True, f"{rel}:{n} :: {line.strip()[:120]}"
    return False, f"{rel} 里没有 /{pattern}/"


PROBE: dict[str, tuple[int | None, object, float]] = {}


def probe(name: str, path: str):
    result = http(path)
    PROBE[name] = result
    return result


def main() -> int:
    health, _, _ = http("/health")
    if health != 200:
        print(f"ABORT 后端不可达（{ORIGIN}/health → {health}）：没有真后端就不许出对账结论")
        return 2

    questions = probe("questions", "/api/research/questions")
    qid = first_id(questions[1], "questions")
    probe("rq_detail", f"/api/research/questions/{qid}" if qid else "/api/research/questions")
    graph_scoped = probe("graph_scoped",
                         f"/api/graph?research_question_id={qid}&hops=1" if qid else "/api/graph")
    graph_all = probe("graph_all", "/api/graph")
    entities = probe("entities", "/api/entities?limit=5")
    eid = first_id(entities[1], "entities")
    probe("entity", f"/api/entities/{eid}" if eid else "/api/entities")
    facts = probe("facts", "/api/fact_candidates?limit=5")
    fid = first_id(facts[1], "fact_candidates", "items", "facts")
    probe("fact", f"/api/fact_candidates/{fid}" if fid else "/api/fact_candidates")
    claims = probe("claims", "/api/claims?limit=5")
    cid = first_id(claims[1], "claims")
    probe("claim", f"/api/claims/{cid}" if cid else "/api/claims")
    sources = probe("sources", "/api/sources?limit=5")
    vid = first_id(sources[1], "sources")
    probe("reader", f"/api/sources/{vid}/reader" if vid else "/api/sources")
    probe("evidence_missing", "/api/evidence/does-not-exist-xyz")
    probe("gates", "/api/gates")
    probe("identity", "/api/storage/identity")
    probe("coverage", "/api/coverage")
    probe("coverage_scoped_nomatch", "/api/coverage?scope_key=NO_SUCH_SCOPE_xyz")
    probe("runs", "/api/research/runs")
    rid = first_id(PROBE["runs"][1], "runs")
    probe("golden_runs", "/api/golden/runs")
    probe("golden_cases", "/api/golden/cases")
    probe("acq_evidence_missing", "/api/acquisition/evidence/no-such-job")
    probe("variants_missing", "/api/variants/no-such-group")
    probe("coverage_calc", "/api/coverage/calculation")
    probe("observations", f"/api/datasets/{vid}/observations" if vid else "/api/datasets/x/observations")
    probe("hypotheses_list", "/api/research/hypotheses")
    probe("modules", "/api/system/modules")
    probe("jobs", "/api/jobs?limit=5")
    probe("audit", "/api/audit?limit=5")
    probe("versions", "/health")
    probe("content_legacy", f"/api/sources/versions/{vid}/content" if vid else "/api/sources/versions/x/content")

    # ---- 源码侧事实（不靠记忆） ------------------------------------------------
    locked = json.loads((PROJECT / "hcis" / "CODE_LOCK_MANIFEST.json")
                        .read_text(encoding="utf-8")).get("locked_files", [])
    code_facts = {
        "level_a_locked_count": len(locked),
        "level_a_paths": [f.get("path") for f in locked],
        "job_class_located": file_has("hcis/domain/models.py", r"class Job\b"),
        "job_has_started_at_column": file_has("hcis/domain/models.py", r"started_at"),
        "hypothesis_has_type_column": file_has("hcis/domain/models.py", r"hypothesis_type"),
        "static_files_mounted": file_has("hcis/main.py", r"StaticFiles|mount\("),
        "graph_has_limit_param": file_has("hcis/api/routes/search.py", r"limit"),
        "coverage_uses_scope_key": file_has("hcis/services/coverage.py", r"scope_key"),
    }

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "origin": ORIGIN,
        "status_vocabulary": sorted(STATUSES),
        "probes": {name: {"http_status": val[0], "elapsed_sec": round(val[2], 3),
                          "top_keys": keys_of(val[1]),
                          "sample": (json.dumps(val[1], ensure_ascii=False)[:400]
                                     if not isinstance(val[1], str) else val[1])}
                   for name, val in PROBE.items()},
        "code_facts": code_facts,
        "ids_used": {"question": qid, "entity": eid, "fact": fid, "claim": cid, "version": vid,
                     "run": rid},
    }
    dest = ROOT / "reports" / "phase_e_gap_probe_facts.json"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for name, (status, payload, elapsed) in PROBE.items():
        print(f"{name:26s} {status} {elapsed:6.2f}s  {json.dumps(keys_of(payload), ensure_ascii=False)[:96]}")
    print(f"\nfacts → {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
