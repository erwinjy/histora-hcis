"""Process settings.

Database and workspace locations are *not* decided here: they are resolved per
run by ``hcis.storage.runtime`` so a user-selected workspace on a non-system
drive, a Chinese path, or an unplugged removable disk all behave the same. This
module only carries application identity and optional environment overrides used
by tests and advanced deployments.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="HCIS_", env_file=".env", extra="ignore")

    app_version: str = "0.2.0"
    schema_version: str = "0002"
    framework_version: str = "1.0"
    bundle_version: str = "1.7"
    extraction_schema_version: str = "rc0-1"
    third_party_lock_version: str = "1.3"

    # Optional explicit overrides. When unset, the workspace pointer file wins.
    workspace_root: Optional[Path] = None
    database_url: Optional[str] = None

    api_host: str = "127.0.0.1"
    api_port: int = 8765

    max_retries: int = 2
    preserve_raw_model_outputs: bool = True
    incremental_recompute: bool = True
    allow_cloud_for_local_only_sources: bool = False
    #: RC1-STO-6 -- explicitly trusted import areas, joined by the OS path separator.
    #: Empty by default: a caller-supplied import path is otherwise only readable from a
    #: registered PRIMARY/SOURCE library or from the authorised acquisition staging area.
    import_trusted_dirs: str = ""

    log_level: str = "INFO"


settings = Settings()
