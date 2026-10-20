"""Version identity carried by every derived record.

Reproducibility (docs/35) requires that a derived object can say which
application, schema, prompt, rule and third-party build produced it, so these
values are read from one place instead of being hard-coded at each call site.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

APP_VERSION = os.environ.get("HCIS_APP_VERSION", "0.2.0")
SCHEMA_VERSION = "0002"
LOCKED_SCHEMA_REVISION = "0001"
EXTENSION_SCHEMA_REVISION = "0002"
FRAMEWORK_VERSION = "1.0"
FRAMEWORK_ADDENDUM_VERSION = "1.1"
BUNDLE_VERSION = "1.7"
EXTRACTION_SCHEMA_VERSION = os.environ.get("HCIS_EXTRACTION_SCHEMA_VERSION", "rc0-1")
THIRD_PARTY_MANIFEST_VERSION = "1.3"

REPO_ROOT = Path(__file__).resolve().parents[2]
LOCK_RESOLVED_PATH = REPO_ROOT / "third_party" / "third_party.lock.resolved.json"


def third_party_lock_version() -> str:
    """Hash of the resolved lockfile, so a run can state exactly which
    third-party build it used."""
    if not LOCK_RESOLVED_PATH.exists():
        return "UNRESOLVED"
    return hashlib.sha256(LOCK_RESOLVED_PATH.read_bytes()).hexdigest()[:16]


def third_party_lock_resolved() -> dict:
    if not LOCK_RESOLVED_PATH.exists():
        return {"status": "UNRESOLVED", "components": {}}
    try:
        return json.loads(LOCK_RESOLVED_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"status": "CORRUPT", "components": {}}


def build_versions() -> dict:
    return {
        "application_version": APP_VERSION,
        "database_schema_version": SCHEMA_VERSION,
        "locked_schema_revision": LOCKED_SCHEMA_REVISION,
        "extension_schema_revision": EXTENSION_SCHEMA_REVISION,
        "extraction_schema_version": EXTRACTION_SCHEMA_VERSION,
        "framework_version": FRAMEWORK_VERSION,
        "framework_addendum_version": FRAMEWORK_ADDENDUM_VERSION,
        "bundle_version": BUNDLE_VERSION,
        "third_party_manifest_version": THIRD_PARTY_MANIFEST_VERSION,
        "third_party_lock_version": third_party_lock_version(),
    }


def stable_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def sha256_of(payload: Any) -> str:
    return hashlib.sha256(stable_json(payload).encode("utf-8")).hexdigest()
