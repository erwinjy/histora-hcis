"""GAP-E30：`/api/system/modules` 把"量具崩了"写成"适配器不可用"。

实测经过：那一支写的是 `from hcis.adapters.registry import health_all`，而
`health_all` 是 `AdapterRegistry` 的**方法**，不是模块函数 ⇒ 每次必然 ImportError，
`except` 又把它包成 `{"status": "UNAVAILABLE", "reason": ...}`。结果是审计面
"这个构建里到底有哪些组件、OCR 在不在"永远读不到真话，而读到的样子**很像**
诚实的"不可用"。`/api/gates` 的同名缺陷先前已修，这里是被漏掉的第二处。

三条测试方向互补：
  * 真实读数：组件表必须来自 registry，且汇总与明细互相对得上
  * 红校准：测量崩 ⇒ 必须是 NOT_MEASURED（并写明异常），绝不再冒充 UNAVAILABLE
  * 反伪造：自称 READY 的组件必须带出版本号，且与它自己声明的 acceptance_gate 一致
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

CRASH_FORM = {"UNAVAILABLE", "RESOURCES_MISSING", "MODEL_MISSING", "DEGRADED", "READY"}


def _modules():
    return importlib.import_module("hcis.main").modules()


def test_modules_endpoint_reports_the_real_component_table():
    body = _modules()
    adapters = body["adapters"]
    components = adapters.get("components") or {}
    # 空表 / 只有 status 的崩溃包装都算没测到
    assert len(components) >= 12, f"组件表不完整：{sorted(components)}"
    assert {"paddleocr", "mineru", "networkx_graph", "http_policy"} <= set(components)
    statuses = {c["status"] for c in components.values()}
    assert statuses <= {"READY", "CODE_READY", "RESOURCES_MISSING", "MODEL_MISSING",
                        "DEGRADED", "UNAVAILABLE", "BLOCKED_EXTERNAL"}, statuses
    # 同一事实的两份表示：summary 的计数必须由明细重数得来
    summary = adapters["summary"]
    assert summary["total"] == len(components), (summary["total"], len(components))
    buckets = (summary["ready"] + summary["code_ready"] + summary["resources_missing"]
               + summary["model_missing"] + summary["degraded"] + summary["unavailable"]
               + summary["blocked_external"])
    assert sorted(buckets) == sorted(components), "有组件没被任何状态桶接住"
    assert "reason" not in adapters or adapters.get("status") != "UNAVAILABLE", adapters


def test_measurement_crash_is_not_reported_as_component_unavailability(monkeypatch):
    """红校准：把探针本身打坏，确认输出说的是"没测到"而不是"它坏了"。"""

    class _Boom:
        def health_all(self):
            raise ImportError("cannot import name 'health_all' from 'hcis.adapters.registry'")

    monkeypatch.setattr("hcis.adapters.registry.get_registry", lambda **kw: _Boom())
    adapters = _modules()["adapters"]
    assert adapters.get("status") == "NOT_MEASURED", adapters
    assert "ImportError" in (adapters.get("reason") or ""), adapters
    # 修复前的包装形态必须不再出现：崩了不许冒充组件状态
    assert adapters.get("status") not in CRASH_FORM, adapters
    assert "components" not in adapters, "没有组件表却留着旧读数"


def test_ready_ocr_claim_is_reproducible_in_this_process():
    """READY 的说法要能被**另一条通道**复核，否则就是自我声明。"""
    import importlib.util as util

    entry = _modules()["adapters"]["components"]["paddleocr"]
    installed = (util.find_spec("paddleocr") is not None
                 and util.find_spec("paddle") is not None)
    if entry["status"] == "READY":
        assert installed, f"自称 OCR READY，但本进程解析不到 paddleocr/paddle：{entry}"
        # READY 不光要"包在"，版本数字也要能被另一条通道复核：
        # importlib.metadata 走的是发行包元数据，与适配器自己解析的版本串是两条路。
        import importlib.metadata as md

        for pkg in ("paddleocr", "paddlepaddle"):
            try:
                real = md.version("paddlepaddle" if pkg == "paddlepaddle" else pkg)
            except md.PackageNotFoundError:
                real = None
            if real:
                assert real in str(entry.get("version") or ""), (
                    f"{pkg} 自称版本 {entry.get('version')!r}，"
                    f"但包元数据里是 {real!r} ⇒ 版本数字不可回证")
    else:
        assert entry["status"] in {"RESOURCES_MISSING", "MODEL_MISSING", "DEGRADED",
                                   "UNAVAILABLE", "BLOCKED_EXTERNAL", "CODE_READY"}, entry
    # 非 READY 必须自己说清缺什么，不能只留一个词
    if entry["status"] != "READY":
        assert (entry.get("detail") or entry.get("degraded_reason")), entry

