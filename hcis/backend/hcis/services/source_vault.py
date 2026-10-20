"""Immutable Source Vault.

Level-A semantics (docs/02 Immutable Layer, Gate G2/G3): bytes in the vault are
never modified, deleting every derived object must never delete a source, and
ingest is content-addressed so the same file cannot occupy the vault twice.
"""
from __future__ import annotations

import hashlib
import mimetypes
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core import crash_boundaries
from hcis.core.enums import PrivacyClass
from hcis.domain.models import AuditEvent, Source, SourceVersion
from hcis.domain.models_ext import HcisMeta, VaultFixityCheck
from hcis.storage.runtime import StorageUnavailableError, get_runtime

VAULT_MARKER = ".hcis_vault_immutable"


class VaultImmutableError(RuntimeError):
    """A caller tried to mutate vault bytes."""


class SourceVaultService:
    def __init__(self, db: Session, vault_root: Path | str | None = None):
        self.db = db
        self.vault_root = Path(vault_root) if vault_root else self._runtime_vault_root()

    @staticmethod
    def _runtime_vault_root() -> Path:
        res = get_runtime().require()
        return Path(res.paths.source_vault)

    # ------------------------------------------------------------------ hashing
    @staticmethod
    def sha256(path: Path) -> str:
        h = hashlib.sha256()
        with Path(path).open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def sha256_bytes(payload: bytes) -> str:
        return hashlib.sha256(payload).hexdigest()

    # --------------------------------------------------------------------- ingest
    def ingest(self, path: Path, local_only: bool = False, privacy_class: str | None = None,
               source_type: str | None = None, language: str | None = None,
               title: str | None = None, edition: str | None = None,
               license_value: str | None = None, provenance: dict | None = None,
               metadata: dict | None = None, source_id: str | None = None,
               register_incoming_location: bool = True,
               reuse_version_id: str | None = None) -> dict:
        """Copy bytes into a content-addressed location and record identity.

        Returns ``{source_id, source_version_id, sha256, deduplicated, vault_path, blob}``.

        ``reuse_version_id`` is PHASE L3.3-b's convergence, not a second import: the caller
        (the acquisition handoff retrying a crashed attempt) names the ``SourceVersion`` its
        own interrupted run already committed, and asks for the *rest* of the identity --
        ContentBlob, PhysicalLocation -- to be established around it.  The version, its
        Source and its import audit envelopes are then left exactly as they are, so a retry
        cannot grow a second version for one acquisition or a second commit event for one
        commit.  The row is refused, not adopted, if its digest or filename disagree with the
        bytes in front of us.

        ``register_incoming_location`` says whether the *incoming* file, if it already sits
        inside a registered Library, should be recorded as another PhysicalLocation for the
        same digest (PHASE L2.1 records bytes wherever it can see them).  Acquisition passes
        ``False``: its incoming file is the staging artifact, which is a transient working
        copy, not a second home for the original (RC1-L33-5, Owner L3.3-a.1).  A location that
        points at scratch goes stale the moment staging is cleaned and reads as a peer of the
        immutable copy, which is exactly what the READY gate must never be able to claim.

        PHASE L2.1 (RC1-STO-4): ``deduplicated`` now means *the bytes were already
        known* -- the content blob is reused and the vault still holds exactly one
        physical copy per digest.  It no longer means "this is the same historical
        Source": two documentary sources whose bytes happen to match stay two
        Sources, because byte equality is not bibliographic identity.  A caller who
        genuinely means "another edition of the same work" passes ``source_id`` and
        gets a new SourceVersion under that Source.
        """
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(f"source file not found: {path}")
        digest = self.sha256(path)
        resolved_privacy = privacy_class or (PrivacyClass.LOCAL_ONLY.value if local_only
                                             else PrivacyClass.LOCAL_PREFERRED.value)
        from hcis.domain.models_ext import ContentBlob

        bytes_already_known = self.db.scalar(
            select(ContentBlob).where(ContentBlob.sha256 == digest)) is not None
        if source_id is not None and self.db.get(Source, source_id) is None:
            raise KeyError(f"SOURCE_NOT_FOUND:{source_id}")
        get_runtime().gate.check("source_ingest")
        # RC1-L33-4 (Owner L3.3-a.1): nothing in the final vault may change before the last
        # possible refusal.  Marking the root and creating the digest directory used to happen
        # two steps early, so a vault that *rejected* the bytes still left `.hcis_vault_immutable`
        # and an empty `<sha[:2]>/<sha>/` directory behind in the destination Library -- a
        # refusal that mutates is indistinguishable from a partial commit to anyone reading the
        # disk later.  Both now happen only once the write is actually going to happen.
        target_dir = self.vault_root / digest[:2] / digest
        # The directory is named by the digest but the file inside keeps its original
        # name, so "these bytes are already in the vault" cannot be answered by looking
        # at one filename.  Before L2.1 the sha-based short-circuit hid this and the
        # same bytes silently landed twice in the same digest directory; the invariant
        # "one physical copy per digest" has to be enforced where the copy is made.
        already_held = next((p for p in (sorted(target_dir.iterdir())
                                         if target_dir.is_dir() else [])
                             if p.is_file() and not p.name.endswith(".staging")
                             and self.sha256(p) == digest), None)
        if already_held is not None:
            # reuse is a commit path, not a refusal, so the root marker belongs here too
            self.mark_vault_root()
            target = already_held
        else:
            target = target_dir / path.name
            if target.exists() and self.sha256(target) != digest:
                raise VaultImmutableError(f"vault already holds different bytes for {digest} at {target}")
            if not target.exists():
                # PHASE L3.3-b B1: the last point at which the destination can still be left
                # exactly as it was.  Armed, this kills the attempt before the marker, the
                # digest directory or a single byte of the original exist -- which is the
                # only way to show that B1 recovery has *no* final copy to find, rather than
                # assuming it.
                crash_boundaries.hit("B1", site="source_vault.ingest:before-the-final-copy-exists")
                self.mark_vault_root()
                target_dir.mkdir(parents=True, exist_ok=True)
                staging = target.with_suffix(target.suffix + ".staging")
                shutil.copyfile(path, staging)
                if self.sha256(staging) != digest:
                    staging.unlink(missing_ok=True)
                    raise RuntimeError("vault copy checksum mismatch — refusing to record a source "
                                       "whose bytes did not survive the copy")
                fsync(staging)
                staging.rename(target)

        # PHASE L3.3-b B2: the content-addressed original now exists on disk, and *nothing*
        # of this handoff is in the database yet -- no Source, no SourceVersion, no
        # ContentBlob, no PhysicalLocation.  This is the boundary where a filesystem and
        # SQLite would have to be one atomic transaction if they were, and they are not:
        # recovery has to find these bytes by digest and re-establish the rows.
        crash_boundaries.hit("B2", site="source_vault.ingest:final-copy-durable-no-database-row")
        if reuse_version_id is not None:
            # PHASE L3.3-b §4-§7: the caller says "these bytes already have a version row --
            # the one my crashed attempt committed".  The version and its Source are reused
            # and their audit envelopes are *not* written a second time; what recovery has to
            # establish is whatever the abandoned transaction lost, which is the byte
            # identity below.  The three guards are what stop a recovery from quietly
            # adopting somebody else's row.
            version = self.db.get(SourceVersion, str(reuse_version_id))
            if version is None:
                raise KeyError(f"SOURCE_VERSION_NOT_FOUND:{reuse_version_id}")
            if str(version.sha256).lower() != digest:
                raise ValueError(f"REUSE_VERSION_DIGEST_MISMATCH:{version.id}")
            if version.filename != path.name:
                raise ValueError(f"REUSE_VERSION_FILENAME_MISMATCH:{version.id}")
            source = self.db.get(Source, version.source_id)
            if source is None:
                raise KeyError(f"SOURCE_NOT_FOUND:{version.source_id}")
            reused_version_id = version.id
        else:
            reused_version_id = None
            source = (self.db.get(Source, source_id) if source_id else
                      Source(id=str(uuid.uuid4()), canonical_title=title or path.stem,
                             source_type=source_type or guess_source_type(path),
                             language=language or guess_language(path)))
            if source_id is None:
                self.db.add(source)
            version = SourceVersion(
                id=str(uuid.uuid4()), source_id=source.id, sha256=digest, filename=path.name,
                immutable_path=str(target), edition=edition,
                mime_type=mimetypes.guess_type(path.name)[0], license=license_value,
                privacy_class=resolved_privacy,
                metadata_json={
                    "original_path": str(path),
                    "original_filename": path.name,
                    "size_bytes": path.stat().st_size,
                    "ingested_at": datetime.now(timezone.utc).isoformat(),
                    "provenance": provenance or {"method": "USER_SUPPLIED_FILE"},
                    "metadata": metadata or {},
                })
            self.db.add_all([version, AuditEvent(
                id=str(uuid.uuid4()), event_type="SOURCE_IMPORT", actor="SYSTEM",
                object_ref=version.id,
                details_json={"sha256": digest, "vault_location": self._described(target),
                              "privacy_class": resolved_privacy,
                              "bytes_already_known": bytes_already_known,
                              "logical_source_reused": source_id is not None})])
            if bytes_already_known:
                # an audit trail for the case that used to be a silent merge
                self.db.add(AuditEvent(id=str(uuid.uuid4()), event_type="SOURCE_DEDUPLICATE",
                                       actor="SYSTEM", object_ref=version.id,
                                       details_json={"sha256": digest,
                                                     "incoming_location": self._described(path),
                                                     "merged_into_source_id": None,
                                                     "meaning": "byte identity reused; this is a "
                                                                "new Source unless the caller "
                                                                "passed source_id"}))
        self.db.commit()
        self._register_byte_identity(digest, path.stat().st_size, target,
                                     mimetypes.guess_type(path.name)[0],
                                     origin="VAULT_INGEST")
        # the incoming file may itself be a copy that lives inside a registered
        # library (a NAS mount, a second drive); that copy is recorded as a
        # location, and nothing about either copy is deleted or moved.  A caller
        # whose incoming file is scratch -- acquisition staging -- asks out of it
        # (RC1-L33-5), because staging is not an authoritative place for an original.
        if (register_incoming_location
                and str(target.resolve(strict=False)) != str(path.resolve(strict=False))):
            self._register_byte_identity(digest, path.stat().st_size, path,
                                         mimetypes.guess_type(path.name)[0],
                                         origin="DUPLICATE_RECOGNITION")
        return {"source_id": source.id, "source_version_id": version.id, "sha256": digest,
                "deduplicated": bytes_already_known, "vault_path": str(target),
                "privacy_class": resolved_privacy, "blob": self._blob_summary(digest),
                "reused_source_version_id": reused_version_id}

    # ------------------------------------------------------- PHASE L2 byte identity
    def _described(self, candidate: Path) -> dict:
        """Name a location in a durable record without publishing the mount point.

        PHASE L3.3-a, Owner §15: an audit envelope is read back years later, exported in a
        support bundle and copied into every workspace backup, so an absolute root written
        there is a permanent disclosure of where the institution keeps its drives -- and it
        goes stale the moment the volume is remounted, which makes it a wrong fact as well as
        a leak.  Library id + relative path answers the same question and survives the move;
        a path inside no registered library is described by shape and length instead.
        """
        text = str(candidate)
        try:
            home = self._vault_registry().contained_in_any_library(candidate)
        except Exception as exc:  # noqa: BLE001 -- a description must not lose the audit
            return {"inside_registered_library": False, "verdict": "NOT_MEASURED",
                    "reason": f"{type(exc).__name__}", "input_length": len(text)}
        if home.get("inside"):
            return {"inside_registered_library": True, "library_id": home.get("library_id"),
                    "relative_path": home.get("relative_path"),
                    "reason": home.get("reason")}
        # the *shape* has to survive Windows: ``Path("/srv/vault/x")`` round-trips to
        # ``\\srv\\vault\\x``, so a rule that only looks for a leading slash would call a POSIX
        # absolute path "relative" and quietly stop covering the third shape the Owner names.
        normalised = text.replace("\\", "/")
        shape = ("UNC_PATH" if normalised.startswith("//") else
                 "ABSOLUTE_WITH_DRIVE" if len(text) > 1 and text[1] == ":" and text[0].isalpha()
                 else "POSIX_ABSOLUTE" if normalised.startswith("/") else "RELATIVE_OR_UNPARSED")
        return {"inside_registered_library": False, "input_shape": shape,
                "input_length": len(text), "reason": home.get("reason")}

    def _vault_registry(self):
        from hcis.storage.vault_registry import VaultRegistry

        return VaultRegistry(self.db)

    def _register_byte_identity(self, digest: str, byte_size: int, physical_path: Path,
                               media_type: str | None, *, origin: str) -> dict:
        """Record the blob, and a location only where a registered library actually
        holds it.  A path inside no library is left unlocated rather than assigned a
        home it cannot be evidenced with.  Returns the outcome so the caller can put
        it in its own answer; a registry problem never loses the ingest."""
        from hcis.storage.vault_registry import BlobError

        try:
            registry = self._vault_registry()
            blob = registry.register_blob(sha256=digest, byte_size=int(byte_size),
                                         media_type=media_type, origin=origin)
            # PHASE L3.3-b B3: the blob for this digest has just been registered and the
            # PhysicalLocation that says *which Library holds it* has not been written.  The
            # two are flushed together and committed together (a few lines below), so a crash
            # here loses both and the durable residue is the SourceVersion from B2 plus the
            # bytes on disk -- recovery therefore has to re-establish blob *and* location,
            # which the registry's idempotence makes safe rather than lucky.
            crash_boundaries.hit("B3", site=f"source_vault._register_byte_identity:{origin}"
                                            ":blob-before-location")
            home = registry.contained_in_any_library(physical_path)
            if not home["inside"]:
                return {"blob_id": blob["blob_id"], "sha256": digest, "location": None,
                        "location_reason": "LEGACY_LOCATION_UNRESOLVED: "
                                           f"{physical_path} is inside no registered library"}
            try:
                location = registry.add_location(blob_id=blob["blob_id"],
                                                library_id=home["library_id"],
                                                relative_path=home["relative_path"])
            except BlobError as exc:
                self.db.rollback()
                return {"blob_id": blob["blob_id"], "sha256": digest, "location": None,
                        "location_reason": str(exc)}
            self.db.commit()
            return {"blob_id": blob["blob_id"], "sha256": digest,
                    "location": {"location_id": location["location_id"],
                                 "library_id": location["library_id"],
                                 "relative_path": location["relative_path"],
                                 "created": location["created"]}}
        except Exception as exc:  # noqa: BLE001 - bookkeeping must not eat the ingest
            self.db.rollback()
            return {"blob_id": None, "sha256": digest, "location": None,
                    "location_reason": f"REGISTRY_BOOKKEEPING_FAILED:{type(exc).__name__}:{exc}"}

    def _blob_summary(self, digest: str) -> dict | None:
        try:
            registry = self._vault_registry()
            blob = registry.blob_for_sha(digest)
        except Exception:  # noqa: BLE001
            return None
        if blob is None:
            return None
        blob["locations"] = registry.locations_for(blob["blob_id"])
        return blob

    def set_privacy_class(self, source_version_id: str, privacy_class: str, reason: str = "") -> dict:
        if privacy_class not in {p.value for p in PrivacyClass}:
            raise ValueError(f"unknown privacy_class: {privacy_class}")
        version = self.db.get(SourceVersion, source_version_id)
        if version is None:
            raise KeyError(source_version_id)
        before = version.privacy_class
        version.privacy_class = privacy_class
        self.db.add(AuditEvent(id=str(uuid.uuid4()), event_type="SOURCE_PRIVACY_CHANGE",
                               actor="USER", object_ref=source_version_id,
                               details_json={"before": before, "after": privacy_class, "reason": reason}))
        self.db.commit()
        return {"source_version_id": source_version_id, "before": before, "after": privacy_class}

    def annotate_ingest_metadata(self, source_version_id: str, patch: dict,
                                 reason: str = "ACQUISITION_PROVENANCE") -> dict:
        """Merge top-level keys into ``metadata_json`` without touching the bytes.

        Vault immutability is about the file: provenance recorded *alongside* a
        version (who supplied it, under which rights decision) may be added after
        a handoff, and every addition is audited. The identity fields — sha256,
        filename, immutable_path — are refused here so no caller can launder a
        rewrite of the source through this method.
        """
        version = self.db.get(SourceVersion, source_version_id)
        if version is None:
            raise KeyError(source_version_id)
        for forbidden in ("sha256", "immutable_path", "filename", "source_id"):
            if forbidden in patch:
                raise ValueError(f"vault identity field cannot be rewritten: {forbidden}")
        merged = dict(version.metadata_json or {})
        merged.update(patch)
        version.metadata_json = merged
        self.db.add(AuditEvent(id=str(uuid.uuid4()), event_type="SOURCE_METADATA_ANNOTATED",
                               actor="SYSTEM", object_ref=source_version_id,
                               details_json={"keys": sorted(patch), "reason": reason}))
        self.db.commit()
        return {"source_version_id": source_version_id, "keys": sorted(patch)}

    # ---------------------------------------------------------------- immutability
    def mark_vault_root(self) -> None:
        self.vault_root.mkdir(parents=True, exist_ok=True)
        marker = self.vault_root / VAULT_MARKER
        if not marker.exists():
            marker.write_text("HCIS Source Vault — content-addressed, append-only. "
                              "Deleting derived data must never delete these bytes.\n", encoding="utf-8")

    def assert_untouched(self, source_version_id: str) -> dict:
        """Hash every reachable copy of this version's bytes and record the verdict.

        Fixity is asked of the registry, not of ``immutable_path``: with a blob the
        copies that are *measured reachable* are hashed, so a second library holding the
        same bytes is checked too, and a library that is simply unmounted is reported as
        offline rather than as drift or as a missing original.
        """
        from hcis.storage.vault_registry import BlobError, VaultRegistry

        version = self.db.get(SourceVersion, source_version_id)
        if version is None:
            raise KeyError(source_version_id)
        registry = VaultRegistry(self.db)
        try:
            blob = registry.blob_for_sha(version.sha256)
        except BlobError as exc:
            raise StorageUnavailableError(f"VAULT_REGISTRY_UNAVAILABLE:{exc.code}",
                                          {"source_version_id": version.id}) from exc
        copies = registry.locations_for(blob["blob_id"]) if blob else []
        if not copies:
            path = Path(version.immutable_path)   # L2.1-LEGACY-READER: pre-L2.1 row, no blob
            resolved_via = "LEGACY_IMMUTABLE_PATH"
            if not path.exists():
                raise StorageUnavailableError(
                    f"VAULT_BYTES_MISSING:{version.sha256}", {"path": str(path),
                                                              "allowed_actions": ["RETRY", "LOCATE_EXISTING_WORKSPACE",
                                                                                  "RESTORE_BACKUP"]})
            actual = self.sha256(path)
            checked = [{"path": str(path), "library_id": None, "outcome":
                        "MATCH" if actual == version.sha256 else "DRIFT"}]
        else:
            resolved_via = "BLOB_LOCATION"
            from hcis.storage.vault_registry import READABLE_STATUSES

            checked = []
            for copy in copies:
                candidate = Path(copy["absolute_path"] or "")
                # a library the operator marked OFFLINE is not to be read even while its
                # files still answer to the filesystem -- fixity must agree with the
                # readers, or a sweep would "verify" bytes the product refuses to serve
                if copy["library_status"] not in READABLE_STATUSES or not candidate.is_file():
                    checked.append({"path": copy["absolute_path"], "library_id": copy["library_id"],
                                    "outcome": "OFFLINE",
                                    "reason": f"LIBRARY_{copy['library_status']}: copy not reachable"})
                    continue
                actual = self.sha256(candidate)
                checked.append({"path": copy["absolute_path"], "library_id": copy["library_id"],
                                "actual": actual,
                                "outcome": "MATCH" if actual == version.sha256 else "DRIFT"})
        drift = [c for c in checked if c["outcome"] == "DRIFT"]
        reachable = [c for c in checked if c["outcome"] in ("MATCH", "DRIFT")]
        if not reachable:
            raise StorageUnavailableError(
                f"CONTENT_OFFLINE:{version.sha256}",
                {"copies": len(checked), "source_present": True, "not_deleted_evidence": True,
                 "allowed_actions": ["RETRY", "LOCATE_EXISTING_WORKSPACE", "RESTORE_BACKUP"]})
        outcome = "DRIFT" if drift else "MATCH"
        actual = (drift or reachable)[0].get("actual") or version.sha256
        self.db.add(VaultFixityCheck(id=str(uuid.uuid4()), source_version_id=version.id,
                                     expected_sha256=version.sha256, actual_sha256=actual,
                                     outcome=outcome, checked_by="FIXITY_SWEEP"))
        self.db.commit()
        return {"source_version_id": version.id, "outcome": outcome, "expected": version.sha256,
                "actual": actual, "path": (drift or reachable)[0]["path"],
                "resolved_via": resolved_via, "copies_checked": len(reachable),
                "copies_offline": len(checked) - len(reachable), "copies": checked}

    def fixity_sweep(self) -> dict:
        results = []
        for version in self.db.scalars(select(SourceVersion)).all():
            try:
                results.append(self.assert_untouched(version.id))
            except StorageUnavailableError as exc:
                code = str(exc.args[0]) if exc.args else ""
                # an unmounted library is not a lost original: counted as offline, and
                # the reason says the evidence is still there
                outcome = "OFFLINE" if code.startswith("CONTENT_OFFLINE") else "MISSING"
                results.append({"source_version_id": version.id, "outcome": outcome,
                                "reason": str(exc),
                                "source_present": outcome == "OFFLINE"})
        drift = [r for r in results if r.get("outcome") not in ("MATCH", "MISSING", "OFFLINE")]
        missing = [r for r in results if r.get("outcome") == "MISSING"]
        offline = [r for r in results if r.get("outcome") == "OFFLINE"]
        return {"checked": len(results), "drift": len(drift), "missing": len(missing),
                "offline": len(offline), "results": results,
                "status": "READY" if not drift and not missing and not offline else "DEGRADED"}

    # ----------------------------------------------------------- derived deletion
    def derived_never_deletes_source(self) -> dict:
        """The spec's G2 guarantee, expressed as a runnable check rather than a
        comment: vault bytes must be reachable from the vault root alone, while
        derived artifacts live outside it."""
        res = get_runtime().require()
        vault = Path(res.paths.source_vault)
        derived = Path(res.paths.derived)
        versions = self.db.scalars(select(SourceVersion)).all()
        outside = [v.id for v in versions if vault not in Path(v.immutable_path).parents
                   and Path(v.immutable_path).parent != vault]
        overlap = str(vault) in str(derived) or str(derived) in str(vault)
        return {"vault": str(vault), "derived": str(derived), "version_count": len(versions),
                "versions_outside_vault": outside, "derived_overlaps_vault": overlap,
                "status": "PASS" if not outside and not overlap else "FAIL"}

    def storage_roots(self) -> dict:
        res = get_runtime().require()
        return {"workspace_id": res.workspace_id, "database": res.paths.database,
                "source_vault": res.paths.source_vault, "derived": res.paths.derived,
                "cache": res.paths.cache, "logs": res.paths.logs, "backups": res.paths.backups}

    # ------------------------------------------------------------------ artifacts
    def record_derived_artifact(self, source_version_id: str | None, kind: str, payload: dict,
                                component: str | None = None, component_version: str | None = None,
                                model_version: str | None = None, prompt_version: str | None = None,
                                schema_valid: bool | None = None, diagnostics: dict | None = None) -> dict:
        """Raw parser/OCR/model output, stored outside the truth tables so a bad
        model response can never masquerade as knowledge (docs/16)."""
        from hcis.domain.models_ext import ParsedArtifact
        from hcis.core.versions import sha256_of
        res = get_runtime().require()
        artifact_dir = Path(res.paths.derived) / "artifacts" / (kind.lower())
        artifact_dir.mkdir(parents=True, exist_ok=True)
        artifact_id = str(uuid.uuid4())
        storage_path = artifact_dir / f"{artifact_id}.json"
        import json
        storage_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str),
                                encoding="utf-8")
        digest = sha256_of(payload)
        row = ParsedArtifact(id=artifact_id, source_version_id=source_version_id, kind=kind,
                             storage_path=str(storage_path), sha256=digest, payload_json={},
                             diagnostics_json=diagnostics or {}, component=component,
                             component_version=component_version, model_version=model_version,
                             prompt_version=prompt_version, schema_valid=schema_valid)
        self.db.add(row)
        self.db.commit()
        return {"artifact_id": artifact_id, "sha256": digest, "path": str(storage_path)}

    def _audit(self, event_type: str, object_ref: str, details: dict) -> None:
        self.db.add(AuditEvent(id=str(uuid.uuid4()), event_type=event_type, actor="SYSTEM",
                               object_ref=object_ref, details_json=details))
        self.db.commit()


def fsync(path: Path) -> None:
    """Best-effort durability flush.

    On Windows an fsync-equivalent needs a writable handle, and a read-only
    handle raises EBADF; durability of an already-closed copy is verified by the
    checksum re-read in ingest, so a failure here is not a data-loss condition.
    """
    import os
    for flags in (os.O_RDWR, os.O_RDONLY):
        try:
            fd = os.open(str(path), flags)
        except OSError:
            continue
        try:
            os.fsync(fd)
        except OSError:
            pass
        finally:
            os.close(fd)
        return


TEXTY = {".txt", ".md", ".csv", ".tsv", ".json", ".xml", ".html", ".htm", ".epub"}
IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
TABULAR = {".csv", ".tsv", ".xlsx", ".xls"}


def guess_source_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return "PDF"
    if suffix in TABULAR:
        return "STRUCTURED_DATASET"
    if suffix in IMAGES:
        return "IMAGE_SCAN"
    if suffix in TEXTY:
        return "NARRATIVE_TEXT"
    return "OTHER"


LANGUAGE_CODES = {"zh", "lzh", "man", "ko", "ja", "pt", "es", "la", "en", "bo", "ug", "sa"}


def guess_language(path: Path) -> str | None:
    stem = path.stem.lower()
    for token in stem.replace("-", "_").split("_"):
        if token in LANGUAGE_CODES:
            return token
    return None
