"""起一个"有真原件字节"的一次性工作区，用来验 §5.5 的 UI 真渲染。

为什么不用现成的 dev 服务器：
* 真工作区 real_workspace 的 lifespan 会 init_db() ⇒ 写 workspace.json 的
  database_created_at 与 hcis_meta。那是用户的库，不能为了拍张图去动它。
* 副本工作区 phase_e_copy 的 immutable_path 指向 real_workspace 的史料库 ⇒
  边界检查按设计判 403，UI 只能显示"不可读取"。

所以这里建一个临时工作区，把**真 PDF 的字节复制**进它自己的史料库（只读原件，不写回），
按真实 ingest 之后的形状建 SourceVersion 行，然后起 uvicorn。
用完删目录即可，不留残留。

用法：python scripts/phase_e_serve_temp_workspace.py [port]
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import sqlite3
import sys
import tempfile
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROJECT = ROOT.parent
BACKEND = PROJECT / "hcis" / "backend"
sys.path.insert(0, str(BACKEND))

REAL_DB = PROJECT / "hcis" / ".runtime" / "real_workspace" / "資料庫" / "hcis.db"


def pick_real_original() -> tuple[Path, dict]:
    """从真库里只读取一个 PDF 版本的（路径, 元数据）。只读，绝不写。"""
    con = sqlite3.connect("file:" + REAL_DB.as_posix() + "?mode=ro", uri=True)
    try:
        rows = con.execute("select id,source_id,sha256,filename,immutable_path,mime_type,"
                           "privacy_class,license from source_versions "
                           "where lower(filename) like '%.pdf' order by filename limit 1").fetchone()
    finally:
        con.close()
    if not rows:
        raise SystemExit("真库里没有 PDF 版本，无法验字节渲染")
    keys = ("id", "source_id", "sha256", "filename", "immutable_path", "mime_type",
            "privacy_class", "license")
    meta = dict(zip(keys, rows))
    src = Path(meta["immutable_path"])
    if not src.is_file():
        raise SystemExit(f"原件不在：{src}")
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    if digest != meta["sha256"]:
        raise SystemExit(f"原件哈希不符：{digest[:12]} != {meta['sha256'][:12]} —— 停止，不拿对不上的字节演示")
    return src, meta


def build_workspace(tmp: Path, src: Path, meta: dict) -> tuple[str, str]:
    from hcis.storage.workspace import LocalWorkspaceManager

    root = tmp / "字節驗證 工作區"
    mgr = LocalWorkspaceManager(root)
    paths = mgr.create(str(root))
    marker = json.loads((root / "workspace.json").read_text(encoding="utf-8"))
    vault_target = Path(paths.source_vault) / src.parent.name / src.name
    vault_target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, vault_target)
    if hashlib.sha256(vault_target.read_bytes()).hexdigest() != meta["sha256"]:
        raise SystemExit("复制后哈希变了 ⇒ 演示数据不可信，停止")

    from hcis.core.db import init_db, session_scope
    os.environ["HCIS_WORKSPACE_ROOT"] = str(root)
    os.environ["HCIS_APP_CONFIG_DIR"] = str(tmp / "cfg")
    (tmp / "cfg").mkdir(parents=True, exist_ok=True)
    from hcis.storage.runtime import get_runtime
    get_runtime(reload=True).initialize(str(root))
    init_db()
    version_id = "ver-" + meta["sha256"][:12]
    with session_scope() as s:
        from hcis.domain.models import Source, SourceVersion

        if s.get(Source, "src-bytes-demo") is None:
            s.add(Source(id="src-bytes-demo", canonical_title="大明英宗睿皇帝實錄 卷九十一（字节验证副本）",
                         source_type="SCANNED_BOOK", language="lzh"))
        if s.get(SourceVersion, version_id) is None:
            s.add(SourceVersion(id=version_id, source_id="src-bytes-demo", sha256=meta["sha256"],
                                filename=meta["filename"], immutable_path=str(vault_target),
                                mime_type=meta["mime_type"] or "application/pdf",
                                privacy_class="LOCAL_PREFERRED", license=meta["license"]))
        s.commit()
    return version_id, str(root)


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    src, meta = pick_real_original()
    tmp = Path(tempfile.mkdtemp(prefix="hcis_bytes_ui_"))
    version_id, root = build_workspace(tmp, src, meta)
    if not port:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]

    print(json.dumps({"workspace": root, "version_id": version_id,
                      "port": port, "tmp": str(tmp),
                      "reader_url": f"http://127.0.0.1:{port}/reader/{version_id}"},
                     ensure_ascii=False))
    sys.stdout.flush()
    from hcis.main import app
    import uvicorn

    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
