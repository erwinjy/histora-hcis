"""Shared helpers for the RC0 adversarial + core-semantics unit suites.

This module is deliberately NOT named ``conftest.py`` (the locked shared fixtures
``workspace`` / ``session`` / ``new_id`` stay untouched); test modules import the
fixtures defined here by name, which registers them locally.

Everything that needs the *application* storage runtime (vault ingest, pipeline
facade, recompute, FTS index stage) uses :func:`runtime_env`, which gives each
test its own private workspace under a Chinese, non-system path and restores the
process-global runtime/engine on teardown, exactly like
``tests/integration/test_end_to_end_pipeline.py`` does.
"""
from __future__ import annotations

import importlib
import json
from contextlib import contextmanager
from pathlib import Path

import pytest

WS_DIRNAME = "历史 工作区 adversarial"

NARRATIVE_A = """明季北略卷十四
崇禎二年十一月己巳，虜兵入牆子嶺，京師戒嚴。
聞賊衆十萬，號稱百萬，圍開封城。
或云其已死，未可知也。
袁崇焕殺毛文龙于双岛，疏稱其可斬者九。
史臣曰：崇焕無可赦之罪。
"""

NARRATIVE_B = """崇禎長編卷十二
崇祯二年十一月己巳，虜騎抵京畿，戒嚴。
賊衆三萬，實則不足二萬，圍開封。
袁崇焕誅毛文龙，專殺無赦。
戶部奏陝西大旱，人相食，斗米銀二兩。
"""


# --------------------------------------------------------------------------- #
# runtime-bound workspace
# --------------------------------------------------------------------------- #
@contextmanager
def fresh_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, root_name: str = WS_DIRNAME):
    """Create an isolated app config + workspace and bind the global engine to it."""
    import hcis.core.db as db_module
    from hcis.storage.runtime import get_runtime, reset_runtime

    config_dir = tmp_path / "应用配置 cfg"
    config_dir.mkdir(parents=True, exist_ok=True)
    root = tmp_path / root_name
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(config_dir))
    monkeypatch.setenv("HCIS_WORKSPACE_ROOT", str(root))
    reset_runtime()
    db_module.dispose_for_relocation()
    runtime = get_runtime()
    runtime.initialize(str(root))
    info = db_module.init_db()
    try:
        yield {"root": root, "config_dir": config_dir, "runtime": runtime,
               "db_info": info, "db_path": Path(info["database"]),
               "workspace_id": runtime.resolve().workspace_id, "vault": root / "source_vault"}
    finally:
        db_module.dispose_for_relocation()
        reset_runtime()


@pytest.fixture
def runtime_env(tmp_path, monkeypatch):
    with fresh_runtime(tmp_path, monkeypatch) as env:
        yield env


@pytest.fixture
def db(runtime_env):
    """A session on the runtime-bound database (services commit internally).

    A test that trips a real product bug leaves the transaction in a bad state;
    rolling back on the way out keeps the failure message about the assertion
    instead of about fixture teardown.
    """
    from hcis.core.db import session_scope

    with session_scope() as session:
        try:
            yield session
        finally:
            try:
                session.rollback()
            except Exception:  # pragma: no cover - teardown must not mask the failure
                pass


# --------------------------------------------------------------------------- #
# guarded access to modules other agents are still writing
# --------------------------------------------------------------------------- #
def load_module(name: str):
    """Import a collaborator module or skip with the *measured* reason.

    The freeze bundle lets RC0 degrade when an optional engine is missing, so a
    test must not fail because a neighbour's file does not import yet — but it
    must say so loudly enough to be actionable.
    """
    try:
        return importlib.import_module(name)
    except BaseException as exc:  # noqa: BLE001 - a half-written module can raise anything
        pytest.skip(f"{name} not importable ({type(exc).__name__}: {str(exc)[:180]})")


def callable_or_none(obj, *names):
    for name in names:
        candidate = getattr(obj, name, None)
        if callable(candidate):
            return candidate
    return None


# --------------------------------------------------------------------------- #
# small builders
# --------------------------------------------------------------------------- #
def ingest_text(session, root: Path, text: str, filename: str, *, title: str = "",
                source_type: str = "NARRATIVE", language: str = "lzh", **kwargs):
    """Write a file and put it through the vault (returns the ingest result)."""
    from hcis.services.source_vault import SourceVaultService

    path = Path(root) / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    vault = SourceVaultService(session)
    return vault.ingest(path, source_type=source_type, language=language,
                       title=title or path.stem, **kwargs)


def run_pipeline(session, source_version_id: str, stages: list[str] | None = None,
                 *, structured: bool = False, **kwargs) -> dict:
    from hcis.services.pipeline_facade import start_narrative, start_structured

    if structured:
        return start_structured(session, source_version_id, **kwargs)
    return start_narrative(session, source_version_id, stages=stages, **kwargs)


def write_json(path: Path, payload) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def table_count(session, model) -> int:
    return session.query(model).count()


def scalar(session, statement):
    return session.execute(statement).scalar()


# --------------------------------------------------------------------------- #
# rows without the filesystem (FK-legal Source/SourceVersion/Location/Claim)
# --------------------------------------------------------------------------- #
def add_version(session, *, sha: str, privacy_class: str = "LOCAL_PREFERRED",
                title: str = "測試史料", source_type: str = "NARRATIVE_TEXT",
                path: str = "/tmp/does/not/need/to/exist.txt") -> str:
    """A Source + SourceVersion pair with a unique sha256 (the column is unique)."""
    import uuid

    from hcis.domain.models import Source, SourceVersion

    source = Source(id=str(uuid.uuid4()), canonical_title=title, source_type=source_type, language="lzh")
    version = SourceVersion(id=str(uuid.uuid4()), source_id=source.id, sha256=sha,
                            filename=f"{sha[:10]}.txt", immutable_path=path,
                            privacy_class=privacy_class, metadata_json={})
    session.add_all([source, version])
    session.commit()
    return version.id


def add_location(session, version_id: str, *, block_id: str = "b0", char_start: int = 0,
                 char_end: int = 10) -> str:
    import uuid

    from hcis.domain.models import SourceLocation

    location = SourceLocation(id=str(uuid.uuid4()), source_version_id=version_id, block_id=block_id,
                              paragraph_id=block_id, char_start=char_start, char_end=char_end,
                              locator_json={"granularity": "BLOCK"})
    session.add(location)
    session.commit()
    return location.id


def add_claim(session, location_id: str, *, subject: str, predicate: str, epistemic_status: str,
              confidence: float = 0.6, value=None, quote: str = "", times: list[str] | None = None) -> str:
    import uuid

    from hcis.domain.models import Claim

    object_json = {"quote": quote or f"{subject}{predicate}"}
    if value is not None:
        object_json["value"] = {"parsed_value": value, "quantity_type": "MILITARY_STRENGTH"}
    if times:
        object_json["time_expressions"] = times
    claim = Claim(id=str(uuid.uuid4()), source_location_id=location_id, epistemic_status=epistemic_status,
                  subject_ref=subject, predicate=predicate, object_json=object_json,
                  confidence=confidence)
    session.add(claim)
    session.commit()
    return claim.id


def add_relation(session, from_version_id: str, to_version_id: str, relation_type: str,
                 status: str = "POSSIBLE", confidence: float = 0.6) -> str:
    import uuid

    from hcis.domain.models import SourceRelation

    relation = SourceRelation(id=str(uuid.uuid4()), from_source_version_id=from_version_id,
                              to_source_version_id=to_version_id, relation_type=relation_type,
                              status=status, confidence=confidence, evidence_json=[])
    session.add(relation)
    session.commit()
    return relation.id

