"""§5 原始字节出口的安全契约（GAP-E16 / G-R1）。

这个端点是全项目里唯一"按 id 吐出本机文件字节"的地方，所以它同时也是唯一
值得被路径穿越、越界链接、隐私分级、Range 语义逐条打的接口。

判定分两侧（只朝一个方向过的检查等于没检查）：
* 合法请求必须真拿到字节、真带 ETag/Content-Length/Accept-Ranges，Range 真回 206；
* 每一种越界尝试都必须被拒，且响应里不得出现本机绝对路径、不得泄漏 win.ini 之类内容。
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from hcis.api.deps import get_session  # noqa: E402
from hcis.api.routes.sources import _parse_range  # noqa: E402
from hcis.api.routes.sources import router as sources_router  # noqa: E402
from hcis.domain.models import Source, SourceVersion  # noqa: E402
from hcis.storage.runtime import StorageRuntime  # noqa: E402
from hcis.storage.workspace import LocalWorkspaceManager  # noqa: E402

PDF_BYTES = b"%PDF-1.4\n" + bytes(range(256)) * 8 + b"\n%%EOF\n"
OUTSIDE_MARK = b"FOR-NOT-A-LEAK-MARKER"


@pytest.fixture
def vault(tmp_path, session, workspace, monkeypatch):
    """真工作区 + 真史料库目录 + 真文件，不是内存 dict。"""
    root = workspace["root"]
    marker = json.loads((root / "workspace.json").read_text(encoding="utf-8"))
    rt = StorageRuntime({"first_run_complete": True, "workspace_root": str(root),
                         "workspace_id": marker["workspace_id"],
                         "components": LocalWorkspaceManager(root)._marker_components(marker),
                         "storage_state": "READY"})
    monkeypatch.setattr("hcis.storage.runtime.get_runtime", lambda reload=False: rt)

    vault_dir = Path(workspace["paths"].source_vault)
    vault_dir.mkdir(parents=True, exist_ok=True)
    inside = vault_dir / "ab" / "doc.pdf"
    inside.parent.mkdir(parents=True, exist_ok=True)
    inside.write_bytes(PDF_BYTES)

    # 库里必须真 stamped 过身份，否则 runtime 会判 STORAGE_UNAVAILABLE（paths=None），
    # 那正是本端点要显式回 503 的情形 —— 先把它铺平，才能测到字节路径。
    from hcis.domain.models_ext import HcisMeta

    if session.get(HcisMeta, "workspace_id") is None:
        session.add(HcisMeta(key="workspace_id", value=marker["workspace_id"]))
        session.commit()

    # 库外放一个"绝不能被读到"的文件，作为泄漏判据
    outside = tmp_path / "outside"
    outside.mkdir(exist_ok=True)
    (outside / "secret.bin").write_bytes(OUTSIDE_MARK)

    session.add(Source(id="src-1", canonical_title="測試本", source_type="TEXT", language="zh"))
    session.add(SourceVersion(id="ver-ok", source_id="src-1",
                              sha256=hashlib.sha256(PDF_BYTES).hexdigest(),
                              filename="doc.pdf", immutable_path=str(inside),
                              mime_type="application/pdf", privacy_class="LOCAL_PREFERRED"))
    session.add(SourceVersion(id="ver-outside", source_id="src-1", sha256="c" * 64,
                              filename="secret.bin", immutable_path=str(outside / "secret.bin"),
                              privacy_class="LOCAL_PREFERRED"))
    session.add(SourceVersion(id="ver-escape", source_id="src-1", sha256="d" * 64,
                              filename="secret.bin",
                              immutable_path=str(vault_dir / ".." / "outside" / "secret.bin"),
                              privacy_class="LOCAL_PREFERRED"))
    session.add(SourceVersion(id="ver-abs-traversal", source_id="src-1", sha256="e" * 64,
                              filename="win.ini",
                              immutable_path=str(vault_dir / ".." / ".." / ".." / ".." /
                                                 "Windows" / "win.ini"),
                              privacy_class="LOCAL_PREFERRED"))
    session.add(SourceVersion(id="ver-missing", source_id="src-1", sha256="f" * 64,
                              filename="gone.pdf",
                              immutable_path=str(vault_dir / "gone.pdf"),
                              privacy_class="LOCAL_PREFERRED"))
    session.add(SourceVersion(id="ver-local-only", source_id="src-1",
                              sha256="9" * 64,      # sha256 列是 UNIQUE，不能与 ver-ok 同值
                              filename="doc-local-only.pdf", immutable_path=str(inside),
                              mime_type="application/pdf", privacy_class="LOCAL_ONLY"))
    session.add(SourceVersion(id="ver-empty-path", source_id="src-1", sha256="a" * 64,
                              filename="none.pdf", immutable_path="",
                              privacy_class="LOCAL_PREFERRED"))
    session.commit()

    app = FastAPI()
    app.include_router(sources_router)
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app), vault_dir, inside


def _leaks_machine_path(payload) -> bool:
    text = json.dumps(payload, ensure_ascii=False)
    return bool(__import__("re").search(r"[A-Za-z]:\\\\|/[a-z]+/[a-z]+/.*\.pdf", text))


# ------------------------------------------------------------------ 正向：真字节

def test_full_read_returns_real_bytes_and_headers(vault):
    client, _, _ = vault
    r = client.get("/api/sources/versions/ver-ok/content")
    assert r.status_code == 200, r.text
    assert r.content == PDF_BYTES
    assert r.headers["content-type"] == "application/pdf"
    assert int(r.headers["content-length"]) == len(PDF_BYTES)
    assert r.headers["accept-ranges"] == "bytes"
    assert r.headers["etag"] == f'"{hashlib.sha256(PDF_BYTES).hexdigest()}"'
    assert r.headers["x-hcis-privacy"] == "LOCAL_PREFERRED"


def test_range_is_actually_served_as_206(vault):
    """声明 Accept-Ranges 就必须真给 206，否则那行 header 是假话。"""
    client, _, _ = vault
    r = client.get("/api/sources/versions/ver-ok/content", headers={"Range": "bytes=0-9"})
    assert r.status_code == 206, r.text
    assert r.content == PDF_BYTES[:10]
    assert r.headers["content-range"] == f"bytes 0-9/{len(PDF_BYTES)}"
    assert int(r.headers["content-length"]) == 10

    mid = client.get("/api/sources/versions/ver-ok/content", headers={"Range": "bytes=100-199"})
    assert mid.status_code == 206 and mid.content == PDF_BYTES[100:200]

    tail = client.get("/api/sources/versions/ver-ok/content", headers={"Range": "bytes=-16"})
    assert tail.status_code == 206 and tail.content == PDF_BYTES[-16:]

    open_end = client.get("/api/sources/versions/ver-ok/content",
                          headers={"Range": f"bytes={len(PDF_BYTES) - 4}-"})
    assert open_end.status_code == 206 and len(open_end.content) == 4


def test_unsatisfiable_range_is_416_not_silent_200(vault):
    client, _, _ = vault
    r = client.get("/api/sources/versions/ver-ok/content",
                   headers={"Range": f"bytes={len(PDF_BYTES) + 10}-"})
    assert r.status_code == 416
    assert r.headers["content-range"] == f"bytes */{len(PDF_BYTES)}"


def test_if_none_match_gives_304(vault):
    client, _, _ = vault
    etag = client.get("/api/sources/versions/ver-ok/content").headers["etag"]
    r = client.get("/api/sources/versions/ver-ok/content", headers={"If-None-Match": etag})
    assert r.status_code == 304
    assert r.content == b""


def test_unknown_version_is_404(vault):
    client, _, _ = vault
    r = client.get("/api/sources/versions/no-such-version/content")
    assert r.status_code == 404
    assert r.json()["detail"]["code"] == "SOURCE_VERSION_NOT_FOUND"


# ------------------------------------------------------------- §5.4 穿越与越界

@pytest.mark.parametrize("version_id", ["ver-outside", "ver-escape", "ver-abs-traversal"])
def test_paths_outside_the_vault_are_refused(vault, version_id):
    client, _, _ = vault
    r = client.get(f"/api/sources/versions/{version_id}/content")
    assert r.status_code == 403, (version_id, r.status_code, r.text[:120])
    assert r.json()["detail"]["code"] == "OUTSIDE_SOURCE_VAULT"
    # 拒了还不够：不能把越界内容或本机路径吐回去
    assert OUTSIDE_MARK not in r.content
    assert b"[fonts]" not in r.content and b"for 16-bit" not in r.content
    assert not _leaks_machine_path(r.json())


def test_missing_vault_file_is_410_not_placeholder(vault):
    client, _, _ = vault
    r = client.get("/api/sources/versions/ver-missing/content")
    assert r.status_code == 410
    assert r.json()["detail"]["code"] == "VAULT_FILE_MISSING"
    assert r.content == b"" or b"%PDF" not in r.content      # 绝不返回占位字节


def test_unrecorded_path_is_410(vault):
    client, _, _ = vault
    r = client.get("/api/sources/versions/ver-empty-path/content")
    assert r.status_code == 410
    assert r.json()["detail"]["code"] == "VAULT_PATH_UNRECORDED"


def test_traversal_payloads_in_the_url_cannot_reach_the_filesystem(vault):
    """id 是主键，所以越界写法只能落到 404；这里确认它没被当成路径解释。"""
    client, _, _ = vault
    for probe in ["..%2f..%2f..%2fWindows%2fwin.ini", "..\\..\\Windows\\win.ini",
                  "file:///C:/Windows/win.ini", "//share/x", "%2e%2e/%2e%2e/win.ini",
                  "..%252f..%252fwin.ini"]:
        r = client.get(f"/api/sources/versions/{probe}/content")
        assert r.status_code in (404, 422), (probe, r.status_code, r.text[:120])
        assert b"[fonts]" not in r.content and OUTSIDE_MARK not in r.content


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="平台不支持符号链接")
def test_symlink_inside_vault_pointing_outside_is_refused(vault, session, tmp_path):
    """库内放一个指向库外的链接：resolve() 之后必须被判为越界。"""
    client, vault_dir, _ = vault
    target = tmp_path / "outside" / "secret.bin"
    link = vault_dir / "escape-link.bin"
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"本机没有建链接的权限：{type(exc).__name__}")
    session.add(SourceVersion(id="ver-link", source_id="src-1", sha256="b" * 64,
                              filename="escape-link.bin", immutable_path=str(link),
                              privacy_class="LOCAL_PREFERRED"))
    session.commit()
    r = client.get("/api/sources/versions/ver-link/content")
    assert r.status_code in (403, 410), r.text[:160]     # 越界拒读，或解析后文件不存在
    assert OUTSIDE_MARK not in r.content
    assert not _leaks_machine_path(r.json()) if r.status_code >= 400 else True


# ------------------------------------------------------------------ §5.3 隐私

def test_local_only_blocks_remote_client_but_allows_loopback(vault):
    client, _, _ = vault
    assert client.get("/api/sources/versions/ver-local-only/content").status_code == 200
    # dependency_overrides 挂在 app 上，换 TestClient 只改"客户端来自哪里"
    remote = TestClient(client.app, client=("10.20.30.40", 51000))
    r = remote.get("/api/sources/versions/ver-local-only/content")
    assert r.status_code == 403, r.text[:160]
    assert r.json()["detail"]["code"] == "BLOCKED_PRIVACY_POLICY"
    assert PDF_BYTES not in r.content          # 拒了就是没给字节（错误体本身是 JSON，不是文件）
    assert "json" in r.headers.get("content-type", "")
    # 非 LOCAL_ONLY 的版本不受影响（隐私分级不是一刀切地拒服务）
    assert remote.get("/api/sources/versions/ver-ok/content").status_code == 200


def test_reader_no_longer_leaks_absolute_path(vault, session):
    """reader.page_image 只能给同源 URL；本机绝对路径本身就是泄漏。"""
    client, _, inside = vault
    r = client.get("/api/sources/ver-ok/reader?page=1")
    assert r.status_code == 200, r.text
    img = r.json().get("page_image") or {}
    assert img.get("content_url") == "/api/sources/versions/ver-ok/content"
    assert "path" not in img, img
    assert str(inside) not in r.text


# ------------------------------------------------------------- Range 纯函数两侧

@pytest.mark.parametrize("header,size,expected", [
    (None, 100, None),
    ("bytes=0-9", 100, (0, 9)),
    ("bytes=90-", 100, (90, 99)),
    ("bytes=-10", 100, (90, 99)),
    ("bytes=0-9999", 100, (0, 99)),
])
def test_range_parser_accepts_valid(header, size, expected):
    assert _parse_range(header, size) == expected


@pytest.mark.parametrize("header", ["bytes=10-5", "bytes=x-", "items=0-1", "bytes=", "bytes=-0",
                                    "bytes=0-1,2-3", "bytes=200-300"])
def test_range_parser_rejects_invalid(header):
    with pytest.raises(ValueError):
        _parse_range(header, 100)


# ------------------------------------------------- 链接逃逸：本机造不出符号链接时怎么办
def test_boundary_check_fires_whenever_resolution_leaves_the_vault(monkeypatch, tmp_path):
    """Windows 上无特权建符号链接（上面那条会 skip），所以直接测边界判据本身：
    只要 resolve() 落到了库外，就必须判越界 —— 这正是 reparse point 会走的路径。"""
    from hcis.api.routes import sources as S

    vault = tmp_path / "vault"
    (vault / "ab").mkdir(parents=True)
    inside = vault / "ab" / "ok.pdf"
    inside.write_bytes(b"%PDF-1.4")
    assert S._inside_vault(inside, vault) is True

    sneaky = vault / "ab" / "linkish.pdf"
    sneaky.write_bytes(b"x")
    real_resolve = Path.resolve

    def fake_resolve(self, *a, **kw):        # 假装这是一个指向库外的链接
        if self.name == "linkish.pdf":
            return real_resolve(tmp_path / "outside" / "secret.bin")
        return real_resolve(self, *a, **kw)

    monkeypatch.setattr(Path, "resolve", fake_resolve)
    assert S._inside_vault(sneaky, vault) is False, "reparse 解析到库外却没被判越界"
    assert S._inside_vault(inside, vault) is True, "边界判据把好文件也误杀了"


def test_lexical_dotdot_inside_the_vault_is_still_inside(vault, tmp_path):
    """`vault/ab/../cd/f.pdf` 解析后仍在库内 —— 不许把所有带 .. 的路径一律拒掉，
    那样会把合法请求也打死（只朝一个方向过的检查不算检查）。"""
    from hcis.api.routes import sources as S

    vault_dir = Path(workspace_vault_of(vault))
    sneaky = vault_dir / "ab" / ".." / "ab" / "doc.pdf"
    assert S._inside_vault(sneaky, vault_dir) is True


def workspace_vault_of(vault_fixture) -> str:
    client, vault_dir, inside = vault_fixture
    return str(vault_dir)
