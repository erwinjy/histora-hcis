"""Repair the machine-global HCIS config pointer that a test run stomped.

The pointer (%APPDATA%\\HCIS\\app.json) had been overwritten with component paths
pointing into a deleted pytest temp directory. This rewrites it from the *real*
workspace marker, using the product's own helpers, and prints a before/after diff.
A backup copy of the damaged file is written next to it first.
"""
import io
import json
import shutil
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.path.insert(0, r"D:\Project\历史知识库\hcis\backend")

from hcis.storage import app_config                      # noqa: E402
from hcis.storage.workspace import LocalWorkspaceManager  # noqa: E402

REAL_ROOT = Path(r"D:\Project\历史知识库\hcis\.runtime\real_workspace\歷史知識庫 工作區")
pointer = app_config.config_path()
print("pointer:", pointer, "exists:", pointer.is_file())

damaged = json.loads(pointer.read_text(encoding="utf-8")) if pointer.is_file() else {}
backup = pointer.with_name("app.json.damaged-20261010.bak")
shutil.copyfile(pointer, backup)
print("backup ->", backup)

marker = LocalWorkspaceManager(REAL_ROOT).read_marker(REAL_ROOT / "workspace.json")
components = LocalWorkspaceManager(REAL_ROOT)._marker_components(marker)
for name, value in components.items():
    print(f"  component {name}: exists={Path(str(value)).exists()}  {value}")

repaired = dict(damaged)
repaired.update({
    "first_run_complete": True,
    "workspace_root": str(REAL_ROOT),
    "workspace_id": marker["workspace_id"],
    "components": components,
    "storage_state": "READY",
    "last_storage_error": None,
})
app_config.save(repaired)

after = json.loads(pointer.read_text(encoding="utf-8"))
print("--- changed fields ---")
for key in ("workspace_root", "workspace_id", "storage_state", "first_run_complete"):
    print(f"{key}: {damaged.get(key)!r} -> {after.get(key)!r}")
print("components pointed at pytest temp before:",
      "pytest" in json.dumps(damaged.get("components") or {}))
print("components point at pytest temp after :",
      "pytest" in json.dumps(after.get("components") or {}))
print("workspace_id agrees with marker:", after["workspace_id"] == marker["workspace_id"])
