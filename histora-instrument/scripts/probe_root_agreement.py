"""Read-only probe: does _root_agreement fire on HCIS's own canonical layout?

Imports the product's own function (no re-implementation) and runs it against
(a) the original tree's real workspace marker and (b) the relocated audit copy.
Nothing is created, migrated, or written.
"""
import json
import sys
from pathlib import Path

BACKEND = Path(r"D:\Project\历史知识库\hcis\backend")
sys.path.insert(0, str(BACKEND))

from hcis.api.routes.storage import _root_agreement          # noqa: E402
from hcis.storage.workspace import LocalWorkspaceManager     # noqa: E402

CASES = {
    "original_tree": Path(r"D:\Project\历史知识库\hcis\.runtime\real_workspace\歷史知識庫 工作區"),
    "audit_copy": Path(r"D:\AUDIT_E2\历史知识库\hcis\.runtime\phase_e_copy\歷史知識庫 工作區"),
    "exe_runtime": Path(r"D:\AUDIT_E2\历史知识库\desktop\dist\HCIS\runtime\workspace"),
}

out = {}
for name, root in CASES.items():
    marker = root / "workspace.json"
    if not marker.is_file():
        out[name] = {"marker": str(marker), "present": False}
        continue
    declared = LocalWorkspaceManager(root).read_marker(marker)
    status = {"components": {"database": declared.get("database_relative_or_absolute_path")}}
    res = _root_agreement(str(root), marker, status)
    inside = 0
    total = 0
    for f in ("database_relative_or_absolute_path", "source_vault_path", "derived_path",
              "cache_path", "logs_path", "backups_path"):
        v = declared.get(f)
        if v:
            total += 1
            if root.resolve() in Path(str(v)).resolve().parents:
                inside += 1
    out[name] = {
        "marker": str(marker), "present": True,
        "workspace_id": (declared.get("workspace_id") or "")[:8],
        "root_agreement": res["status"],
        "disagreement_fields": [d["field"] for d in res["disagreements"]],
        "components_inside_root": f"{inside}/{total}",
    }

print(json.dumps(out, ensure_ascii=False, indent=2))
