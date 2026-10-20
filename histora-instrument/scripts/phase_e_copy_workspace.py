"""Rewrite a copied workspace marker so it points at the copy, not the original.

Measurement and rebuild experiments run on a copy; the real workspace under
.runtime/real_workspace is never opened by this script.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PATH_FIELDS = ("root_path", "database_relative_or_absolute_path", "source_vault_path",
               "derived_path", "cache_path", "logs_path", "backups_path")


def retarget(marker_path: Path, source_name: str, copy_name: str) -> dict:
    """Replace the workspace directory segment inside every stored path.

    The marker stores Windows-escaped absolute paths, so the rewrite happens on the
    parsed values rather than on the raw text.
    """
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    previous_root = marker.get("root_path")
    changed = {}
    for field in PATH_FIELDS:
        value = marker.get(field)
        if not isinstance(value, str) or source_name not in value:
            continue
        updated = value.replace(source_name, copy_name, 1)
        marker[field] = updated
        changed[field] = updated
    marker["_retargeted_from"] = previous_root
    marker_path.write_text(json.dumps(marker, ensure_ascii=False, indent=2), encoding="utf-8")
    db = Path(marker["database_relative_or_absolute_path"])
    return {"marker": str(marker_path), "rewritten": changed,
            "database_exists": db.exists(),
            "vault_exists": Path(marker["source_vault_path"]).exists(),
            "still_points_at_source": any(source_name in str(v) for v in marker.values()
                                           if isinstance(v, str))}


if __name__ == "__main__":
    copy_root = Path(sys.argv[1])
    source_name, copy_name = sys.argv[2], sys.argv[3]
    marker = next(copy_root.glob("*/workspace.json"))
    print(json.dumps(retarget(marker, source_name, copy_name), ensure_ascii=False, indent=2))
