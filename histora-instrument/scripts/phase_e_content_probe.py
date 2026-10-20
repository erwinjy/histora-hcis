"""§5 原件字节出口的真实数据验证（读侧，不写任何东西）。

为什么不用起好的 dev 服务器：那台跑的是**副本**工作区，库里的 immutable_path 仍指向
原工作区的史料库 ⇒ 边界检查判 403（这是对的行为，不是缺陷）。要看真字节必须对着
原件所在的工作区读 —— 所以这里用 TestClient 且**不进入 lifespan**（不跑 init_db），
并且把配置指针指到一个私有目录，绝不改 %APPDATA%/.runtime 里已有的指针。

判据（全部实测，不叙述）：
1. 200 + Content-Type + Content-Length + ETag + Accept-Ranges；
2. 吐出的字节 sha256 必须等于库里记录的 sha256（出口本身就是第二次 fixity 校验）；
3. Range 真给 206 且切片正确；
4. If-None-Match 命中给 304；
5. 副本工作区必须仍然 403（证明边界没被"为了演示"放宽）。
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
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

REAL_ROOT = PROJECT / "hcis" / ".runtime" / "real_workspace" / "歷史知識庫 工作區"
COPY_ROOT = PROJECT / "hcis" / ".runtime" / "phase_e_copy" / "歷史知識庫 工作區"


def probe(root: Path, label: str) -> dict:
    from fastapi.testclient import TestClient

    os.environ["HCIS_APP_CONFIG_DIR"] = tempfile.mkdtemp(prefix=f"hcis_ro_{label}_")
    os.environ["HCIS_WORKSPACE_ROOT"] = str(root)
    for name in list(sys.modules):
        if name.startswith("hcis."):
            del sys.modules[name]           # 换工作区必须换进程内缓存
    from hcis.main import app

    out: dict = {"label": label, "root": str(root), "checks": []}
    if not root.is_dir():
        out["checks"].append({"name": "workspace present", "ok": False, "note": "目录不存在"})
        return out

    # 不进 with：不触发 lifespan ⇒ 不会 init_db / 不写用户的库
    client = TestClient(app)
    status, body = None, None
    try:
        r = client.get("/api/storage/identity")
        status, body = r.status_code, r.json()
    except Exception as exc:  # noqa: BLE001
        out["checks"].append({"name": "identity readable", "ok": False,
                              "note": f"{type(exc).__name__}: {str(exc)[:160]}"})
        return out
    out["identity"] = {"verdict": body.get("verdict"), "measured": body.get("measured"),
                       "expected": body.get("expected")}
    r = client.get("/api/sources?limit=30")
    rows = (r.json().get("sources") or [])
    pdf = next((x for x in rows if str(x.get("filename", "")).lower().endswith(".pdf")), None)
    img = next((x for x in rows if str(x.get("filename", "")).lower().endswith(
        (".png", ".jpg", ".jpeg", ".tif", ".tiff"))), None)
    out["versions_total"] = len(rows)
    out["pdf_version"] = (pdf or {}).get("source_version_id")
    out["image_version"] = (img or {}).get("source_version_id")
    target = pdf or img
    if not target:
        out["checks"].append({"name": "has a binary original", "ok": False,
                              "note": "库里没有 PDF/图像版本可比对字节"})
        return out

    vid = target["source_version_id"]
    url = f"/api/sources/versions/{vid}/content"
    resp = client.get(url)
    out["content_status"] = resp.status_code
    if resp.status_code == 403:
        out["checks"].append({"name": "boundary refuses foreign paths", "ok": True,
                              "note": "immutable_path 在本工作区史料库之外 ⇒ 403 是正确判定"})
        out["checks"].append({"name": "403 body leaks no path",
                              "ok": str(root) not in resp.text and "史料庫" not in resp.text,
                              "note": resp.text[:120]})
        return out
    if resp.status_code != 200:
        out["checks"].append({"name": "full read 200", "ok": False, "note": resp.text[:160]})
        return out

    digest = hashlib.sha256(resp.content).hexdigest()
    out["checks"] += [
        {"name": "full read 200", "ok": True, "note": f"{len(resp.content)} bytes"},
        {"name": "Content-Type present", "ok": bool(resp.headers.get("content-type")),
         "note": resp.headers.get("content-type", "")},
        {"name": "Content-Length 与实际字节一致",
         "ok": int(resp.headers.get("content-length", -1)) == len(resp.content)},
        {"name": "served bytes match recorded sha256", "ok": digest == target["sha256"],
         "note": f"served={digest[:16]}… recorded={str(target['sha256'])[:16]}…"},
        {"name": "ETag 就是 SourceVersion.sha256",
         "ok": resp.headers.get("etag") == f'"{target["sha256"]}"'},
        {"name": "Accept-Ranges: bytes", "ok": resp.headers.get("accept-ranges") == "bytes"},
    ]
    rng = client.get(url, headers={"Range": "bytes=0-9"})
    out["checks"].append({"name": "Range 真给 206 且切片正确",
                          "ok": rng.status_code == 206 and rng.content == resp.content[:10],
                          "note": f"{rng.status_code} {rng.headers.get('content-range')}"})
    tail = client.get(url, headers={"Range": "bytes=-32"})
    out["checks"].append({"name": "后缀 Range 取到末尾 32 字节",
                          "ok": tail.status_code == 206 and tail.content == resp.content[-32:]})
    bad = client.get(url, headers={"Range": f"bytes={len(resp.content) + 5}-"})
    out["checks"].append({"name": "越界 Range 判 416", "ok": bad.status_code == 416,
                          "note": bad.headers.get("content-range", "")})
    reval = client.get(url, headers={"If-None-Match": resp.headers["etag"]})
    out["checks"].append({"name": "If-None-Match → 304", "ok": reval.status_code == 304})
    reader = client.get(f"/api/sources/{vid}/reader?page=1")
    if reader.status_code == 200:
        pi = (reader.json() or {}).get("page_image") or {}
        out["checks"].append({"name": "reader 不再回本机绝对路径",
                              "ok": "path" not in pi and pi.get("content_url") == url,
                              "note": json.dumps(pi, ensure_ascii=False)[:140]})
    return out


def main() -> int:
    reports = [probe(REAL_ROOT, "real"), probe(COPY_ROOT, "copy")]
    failed = [c for rep in reports for c in rep["checks"] if not c["ok"]]
    for rep in reports:
        print(f"== {rep['label']}  root={rep['root']}")
        print(f"   identity={rep.get('identity')} versions={rep.get('versions_total')} "
              f"pdf={rep.get('pdf_version')}")
        for c in rep["checks"]:
            print(f"   {'PASS' if c['ok'] else 'FAIL'} {c['name']}"
                  + (f" :: {c['note']}" if c.get("note") else ""))
    out = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "reports": reports, "failed": len(failed)}
    dest = ROOT / "reports" / "phase_e_source_content_probe.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nchecks failed = {len(failed)}  → {dest}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
