"""F16：桌面 exe 里没有 OCR 运行时，链路上必须把这一步说成 DEGRADED。

打包取舍写在 desktop/HCIS.spec：paddle / paddleocr / cv2 被排除（约 500MB 且带 GPU DLL）。
于是 RC0 交付的那个 exe 里，扫描件的 OCR 阶段永远不可能真出字。可以被接受的只有
"明说没做"，不能被接受的是静默产出一个空文本层，让读者以为那是原生提取的结果。

这里锁住 stage_ocr 的两条退让分支，并**反向**证明它们不是恒真：
  * 适配器取不到 ⇒ DEGRADED + reason + ocr=NONE
  * 适配器在但健康度不是 READY ⇒ DEGRADED，且把真实健康状态与原因带出来
  * 健康度是 READY ⇒ 代码必须往前走（用"撞进 recognize"当证据），不许也报 DEGRADED
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from hcis.workers import pipeline as P  # noqa: E402


class _FakeVersion:
    # L2.1: the stage asks the library registry where the bytes are.  This file locks
    # the *adapter* branches, so the resolver is stubbed to one honest answer (a .png
    # that is where the version's bytes live) -- never by re-reading immutable_path.
    id = "fake-version"
    sha256 = "a" * 64
    immutable_path = r"W:\vault\ab\cd\abcdef0123456789.page-1.png"


def _stub_resolver(monkey):
    from hcis.storage.vault_registry import VaultRegistry

    def bytes_path(self, version, require_readable=True):
        return (Path(_FakeVersion.immutable_path),
                {"resolved_via": "BLOB_LOCATION", "library_id": "stub",
                 "relative_path": "page-1.png"})

    monkey.setattr(VaultRegistry, "bytes_path", bytes_path, raising=True)


def _patch(monkey, *, adapter, with_vault_stub: bool = False):
    _stub_resolver(monkey)
    monkey.setattr(P, "_version", lambda db, job, payload: _FakeVersion())
    monkey.setattr(P, "_ocr_adapter", lambda: adapter)
    if with_vault_stub:
        # 这一格只问"READY 时代码有没有往前走"，落库不是它的被测面
        monkey.setattr(P, "SourceVaultService",
                       lambda db: type("V", (), {"record_derived_artifact":
                                                 lambda *a, **k: {}})())


def test_missing_adapter_degrades_instead_of_producing_empty_text(monkeypatch):
    _patch(monkeypatch, adapter=None)
    out = P.stage_ocr(None, object(), {})          # type: ignore[arg-type]
    assert out["status"] == "DEGRADED", out
    assert out["ocr"] == "NONE", out
    assert "unavailable" in out["reason"].lower(), out
    # 不许偷偷留下一个"看起来像结果"的字段
    assert not any(k in out for k in ("text", "layers", "ocr_layers")), out


def test_unready_adapter_carries_its_real_health_into_the_reason(monkeypatch):
    health = types.SimpleNamespace(status="RESOURCES_MISSING", version=None,
                                   detail="missing packages: paddleocr,paddlepaddle")
    adapter = types.SimpleNamespace(health=lambda: health,
                                    recognize=lambda *a, **k: (_ for _ in ()).throw(
                                        AssertionError("不该被调用")))
    _patch(monkeypatch, adapter=adapter)
    out = P.stage_ocr(None, object(), {})          # type: ignore[arg-type]
    assert out["status"] == "DEGRADED", out
    assert "RESOURCES_MISSING" in out["reason"], out
    assert "paddleocr" in out["reason"], out
    assert out["ocr_version"] is None, out


def test_ready_adapter_actually_enters_recognition(monkeypatch):
    """反向标定：READY 时若仍走 DEGRADED 分支，这里会拿到那个哨兵异常。"""
    health = types.SimpleNamespace(status="READY", version="paddleocr==0.0-test", detail="")
    sentinel = RuntimeError("SENTINEL: recognition was entered")

    class _Adapter:
        def health(self):
            return health

        def recognize(self, *args, **kwargs):
            raise sentinel

    _patch(monkeypatch, adapter=_Adapter(), with_vault_stub=True)
    try:
        out = P.stage_ocr(None, object(), {})      # type: ignore[arg-type]
    except RuntimeError as exc:
        assert exc is sentinel, exc
        return
    raise AssertionError(f"READY 的适配器没有进入识别，而是被当成不可用：{out}")
