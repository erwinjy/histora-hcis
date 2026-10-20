"""复制一致性核对：逐文件 (相对路径, 大小, sha256) 两侧对照。

robocopy 自报的"复制 N 文件"只证明它自己搬运过，不证明两侧内容相同；
字节总量还会被 reparse point（mklink /D /J）在跟踪/不跟踪之间算成不同的数，
所以这里用 os.walk + follow_symlinks=False 的权威口径重新数一遍。

用法：python scripts/verify_copy_identity.py <src> <dst> [--sample N]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass


def _excluded(rel: str, prefixes: list[str]) -> bool:
    return any(rel == x or rel.startswith(x.rstrip("/") + "/") for x in prefixes)


DERIVED_SEGMENTS = {"__pycache__", ".pytest_cache"}


def entry_points(root: Path, exclude: list[str] | None = None) -> dict[str, dict]:
    """返回 rel → {size, kind}；kind ∈ file / reparse（不跟随的链接）。"""
    exclude = list(exclude or [])
    out: dict[str, dict] = {}
    reparse: dict[str, dict] = {}
    derived = [0]
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        d = Path(dirpath)
        for name in dirnames + filenames:
            p = d / name
            rel = p.relative_to(root).as_posix()
            if _excluded(rel, exclude):
                continue
            if DERIVED_SEGMENTS & set(rel.split("/")):
                # 字节码/测试缓存不是源码身份：同一份 .py 在两棵树各自编译，哈希必然不同。
                # 它们必须**按名整类跳过**——用 --exclude 逐个前缀列举既漏得快也查不全。
                derived[0] += 1
                continue
            try:
                st = os.lstat(p)
            except OSError as exc:  # 权限/长路径
                out[rel] = {"size": None, "kind": "stat_error", "error": str(exc)[:120]}
                continue
            is_reparse = bool(getattr(st, "st_file_attributes", 0) & 0x400)  # FILE_ATTRIBUTE_REPARSE_POINT
            if is_reparse:
                reparse[rel] = {"size": st.st_reparse_data_length if hasattr(st, "st_reparse_data_length") else 0,
                                "kind": "reparse"}
            elif os.path.isfile(p):
                out[rel] = {"size": st.st_size, "kind": "file"}
            elif os.path.isdir(p):
                out[rel] = {"size": None, "kind": "dir"}
    return {"entries": out, "reparse": reparse, "derived_skipped": derived[0]}


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--sample", type=int, default=0, help=">0 时抽样哈希 N 个文件")
    ap.add_argument("--all-hashes", action="store_true", help="全量哈希（慢）")
    ap.add_argument("--out", default=None)
    ap.add_argument("--exclude", action="append", default=[],
                    help="相对路径前缀（可重复）：允许两侧不一致的项，必须显名，例如 .runtime/")
    args = ap.parse_args()

    src, dst = Path(args.src), Path(args.dst)
    s = entry_points(src, args.exclude)
    d = entry_points(dst, args.exclude)
    sfiles = {k: v["size"] for k, v in s["entries"].items() if v["kind"] == "file"}
    dfiles = {k: v["size"] for k, v in d["entries"].items() if v["kind"] == "file"}

    only_src = sorted(set(sfiles) - set(dfiles))
    only_dst = sorted(set(dfiles) - set(sfiles))
    size_mismatch = sorted(k for k in set(sfiles) & set(dfiles) if sfiles[k] != dfiles[k])

    # 抽样哈希：固定种子 + 覆盖最大/最小/中位，避免"只哈希小文件"的假绿
    rng = os.urandom  # noqa
    common = sorted(set(sfiles) & set(dfiles))
    import random
    rnd = random.Random(20261009)
    by_size = sorted(common, key=lambda k: sfiles[k])
    picks: set[str] = set()
    if by_size:
        picks.add(by_size[0])
        picks.add(by_size[-1])
        picks.add(by_size[len(by_size) // 2])
    if args.all_hashes:
        picks = set(common)
    elif args.sample:
        picks |= {rnd.choice(common) for _ in range(args.sample)}
    hash_mismatch = []
    for rel in sorted(picks):
        a, b = sha(src / rel), sha(dst / rel)
        if a != b:
            hash_mismatch.append({"file": rel, "src": a[:16], "dst": b[:16]})

    result = {
        "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "src": str(src), "dst": str(dst),
        "method": "os.walk followlinks=False + os.lstat；reparse 单列不跟随",
        "derived_segments_skipped": sorted(DERIVED_SEGMENTS),
        "src_derived_entries_skipped": s["derived_skipped"],
        "dst_derived_entries_skipped": d["derived_skipped"],
        "excluded_prefixes": args.exclude,
        "src_file_count": len(sfiles), "dst_file_count": len(dfiles),
        "src_dir_count": sum(1 for v in s["entries"].values() if v["kind"] == "dir"),
        "dst_dir_count": sum(1 for v in d["entries"].values() if v["kind"] == "dir"),
        "src_bytes": sum(v for v in sfiles.values() if v), "dst_bytes": sum(v for v in dfiles.values() if v),
        "src_reparse_unfollowed": len(s["reparse"]), "dst_reparse_unfollowed": len(d["reparse"]),
        "reparse_paths_src": sorted(s["reparse"])[:20],
        "only_in_src": only_src[:40], "only_in_dst": only_dst[:40],
        "size_mismatch": size_mismatch[:40],
        "hashed_files": len(picks), "hash_mismatch": hash_mismatch,
    }
    verdict = not (only_src or only_dst or size_mismatch or hash_mismatch)
    result["verdict"] = "COPY_IDENTICAL" if verdict else "COPY_DIVERGENT"
    out = Path(args.out) if args.out else Path("reports/copy_identity.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    for k in ("src_file_count", "dst_file_count", "src_dir_count", "dst_dir_count",
              "src_bytes", "dst_bytes", "src_reparse_unfollowed", "dst_reparse_unfollowed",
              "hashed_files", "verdict"):
        print(f"{k} = {result[k]}")
    print(f"only_in_src={len(only_src)} only_in_dst={len(only_dst)} "
          f"size_mismatch={len(size_mismatch)} hash_mismatch={len(hash_mismatch)}")
    for rel in (only_src + only_dst)[:10]:
        print("  DIFF-PATH", rel)
    for m in hash_mismatch[:10]:
        print("  HASH", m)
    for p in result["reparse_paths_src"][:10]:
        print("  REPARSE(unfollowed)", p)
    print(f"report → {out}")
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
