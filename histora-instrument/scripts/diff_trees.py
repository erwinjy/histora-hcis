"""List files that differ between the original tree and the D:\\GIT copy.

Read-only: never writes into either tree. Reports three buckets.
"""
import os, sys, hashlib, json

SRC = r"D:\Project\历史知识库"
DST = r"D:\Project\历史知识库"
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist",
             "build", ".pnpm-store", "playwright-report", ".cache", ".runtime"}


def walk(root):
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".pytest_cache")]
        for fn in filenames:
            if fn.endswith((".pyc", ".log")):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root).replace("\\", "/")
            try:
                st = os.stat(full)
            except OSError:
                continue
            out[rel] = st.st_size
    return out


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


a, b = walk(SRC), walk(DST)
only_src = sorted(set(a) - set(b))
only_dst = sorted(set(b) - set(a))
common = sorted(set(a) & set(b))
diff = []
for rel in common:
    if a[rel] != b[rel]:
        diff.append((rel, a[rel], b[rel], "SIZE"))
    elif sha(os.path.join(SRC, rel)) != sha(os.path.join(DST, rel)):
        diff.append((rel, a[rel], b[rel], "CONTENT"))

print(json.dumps({
    "src_files": len(a), "dst_files": len(b),
    "only_in_src": only_src, "only_in_dst": only_dst,
    "differ": [{"file": r[0], "src_bytes": r[1], "dst_bytes": r[2], "kind": r[3]} for r in diff],
}, ensure_ascii=False, indent=2))
