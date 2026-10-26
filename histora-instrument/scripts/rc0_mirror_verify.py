"""镜像对账：只比"镜像真正覆盖的范围"。

`verify_copy_identity.py` 的 --exclude 语义是按前缀剪枝，和 robocopy 的 /XD（按目录名整类剪）
不是同一回事；拿它去核一份按目录名排除的镜像，会把本来就该缺席的 dist/.runtime/design-shots
算成"缺失"，于是 verdict 永远是 COPY_DIVERGENT，而这恰恰是正确状态。
所以这里用与 robocopy 完全相同的排除集合，两边同剪，再对账。
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = __import__("io").TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                                            line_buffering=True)

OUT = Path(r"D:\Project\历史知识库\histora-instrument\reports\rc0_mirror_identity.json")
SKIP_DIRS = {"node_modules", "__pycache__", ".venv", "venv", ".git", ".runtime", "dist",
             "build", ".pytest_cache", "playwright-report", "design-shots", ".qoder"}
SKIP_SUFFIX = {".pyc", ".log"}


def walk(root: Path) -> dict:
    out: dict[str, tuple[int, int]] = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_DIRS and not os.path.islink(os.path.join(dirpath, d))]
        for f in filenames:
            if os.path.splitext(f)[1].lower() in SKIP_SUFFIX:
                continue
            p = Path(dirpath) / f
            rel = p.relative_to(root).as_posix()
            st = p.stat()
            out[rel] = (st.st_size, int(st.st_mtime))
    return out


def main() -> int:
    src = Path(sys.argv[1] if len(sys.argv) > 1 else r"D:\Project\历史知识库")
    dst = Path(sys.argv[2] if len(sys.argv) > 2 else r"D:\Project\历史知识库")
    a, b = walk(src), walk(dst)
    only_src = sorted(set(a) - set(b))
    only_dst = sorted(set(b) - set(a))
    size_bad = sorted(k for k in set(a) & set(b) if a[k][0] != b[k][0])
    common = sorted(set(a) & set(b))
    step = max(1, len(common) // 80)
    hash_bad = []
    for k in common[::step]:
        pa, pb = src / k, dst / k
        if pa.stat().st_size != pb.stat().st_size:
            continue
        ha = hashlib.sha256(pa.read_bytes()).hexdigest()
        hb = hashlib.sha256(pb.read_bytes()).hexdigest()
        if ha != hb:
            hash_bad.append(k)
    verdict = ("MIRROR_IDENTICAL" if not only_src and not only_dst and not size_bad
               and not hash_bad else "MIRROR_DIVERGENT")
    payload = {"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "src": str(src), "dst": str(dst), "excluded_dir_names": sorted(SKIP_DIRS),
               "src_files": len(a), "dst_files": len(b),
               "src_bytes": sum(v[0] for v in a.values()),
               "only_in_src": only_src[:20], "only_in_dst": only_dst[:20],
               "size_mismatch": size_bad[:20], "hashed": len(common[::step]),
               "hash_mismatch": hash_bad[:20], "verdict": verdict}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8",
                   newline="\n")
    print(json.dumps({k: payload[k] for k in ("src_files", "dst_files", "only_in_src",
                                              "only_in_dst", "size_mismatch", "hash_mismatch",
                                              "hashed", "verdict")}, ensure_ascii=False, indent=1))
    print(f"→ {OUT}")
    return 0 if verdict == "MIRROR_IDENTICAL" else 1


if __name__ == "__main__":
    sys.exit(main())
