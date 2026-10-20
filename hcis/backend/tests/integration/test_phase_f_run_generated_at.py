"""F6-3 的第二处站点：ResearchRun 的"生成于"必须来自专列，不是行的创建时间。

扫描器（`scripts/rc0_timestamp_semantics_scan.py`）在 `services/research_run.py` 里抓到
`"generated_at": run.created_at...`，与 GAP-E4 同一形状。这里的区别是：
`ResearchRun` 自己**没有** `generated_at` 列，而同一次事务写入的 `ResearchRunManifest` 有
（`ResearchRunManifest.__table__` 实测含 generated_at）。所以专列存在 ⇒ 读数必须走专列；
如果哪天专列没值，就发 null，**不许**回落到 created_at。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import select

BACKEND = Path(__file__).resolve().parents[2]
for p in (str(BACKEND), str(Path(__file__).resolve().parents[1])):
    if p not in sys.path:
        sys.path.insert(0, p)
import conftest_extra as extra  # noqa: E402

from hcis.domain.models import ResearchRun  # noqa: E402
from hcis.domain.models_ext import ResearchRunManifest  # noqa: E402
from hcis.services.research_run import ResearchRunService  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env


def _instant(text: str):
    """比的是**瞬间**不是写法：服务发出的是带 +00:00 的 aware ISO，
    从 SQLite 读回同一列会是不带偏移的 naive ISO —— 字符串不等但同一时刻。
    按字符串断言会把正确的实现判成错（GAP-E4 的量具也是栽在分隔符上，同一课）。"""
    from datetime import datetime, timezone
    dt = datetime.fromisoformat(text)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def test_generated_at_is_read_from_the_manifest_column(db):
    svc = ResearchRunService(db)
    out = svc.record_run(query="崇祯二年京师戒嚴", research_question_id=None)
    manifest = db.scalars(select(ResearchRunManifest).where(
        ResearchRunManifest.research_run_id == out["research_run_id"])).first()
    assert manifest is not None and manifest.generated_at is not None, "专列没有值"
    assert _instant(out["generated_at"]) == _instant(manifest.generated_at.isoformat()), (
        f"返回的『生成于』不是专列那一刻：{out['generated_at']!r} vs "
        f"{manifest.generated_at.isoformat()!r}")
    run = db.get(ResearchRun, out["research_run_id"])
    assert run.created_at is not None
    # 不拿"两个时刻必须不同"当断言：同一事务里两次 now() 撞到同一微秒完全可能，
    # 那种写法只会造出与产品无关的随机红。来源是否专列由上一条 + AST 用例判定。


def test_generated_at_mapping_holds_for_a_second_run(db):
    """第二次 record_run 复跑同一映射（不把"恰好第一次对"当成规律）。"""
    svc = ResearchRunService(db)
    out = svc.record_run(query="第二条", research_question_id=None)
    manifest = db.scalars(select(ResearchRunManifest).where(
        ResearchRunManifest.research_run_id == out["research_run_id"])).first()
    run = db.get(ResearchRun, out["research_run_id"])
    print(f"[F6-3] manifest.generated_at={manifest.generated_at} run.created_at={run.created_at} "
          f"distinct={manifest.generated_at != run.created_at}")
    assert _instant(out["generated_at"]) == _instant(manifest.generated_at.isoformat())


def test_service_source_has_no_created_at_fallback_for_generated_at():
    import ast
    src = (BACKEND / "hcis/services/research_run.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    bad = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and key.value == "generated_at":
                    text = ast.unparse(value)
                    if "created_at" in text:
                        bad.append((node.lineno, text[:120]))
    assert bad == [], f"generated_at 又从 created_at 取值：{bad}"
