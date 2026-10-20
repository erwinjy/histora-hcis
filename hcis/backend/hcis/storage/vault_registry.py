"""PHASE L2: separate byte identity from physical location.

Three concepts, deliberately three places:

* logical Source      -- ``sources`` (bibliographic identity; never a path)
* content blob        -- ``content_blobs`` (immutable bytes, identified by SHA256)
* physical location   -- ``content_blob_locations`` (one library's copy of a blob,
  stored as ``library_id`` + ``relative_path``; the absolute path is *derived*)

Why this exists: while the byte location lived in ``source_versions.immutable_path``
the product silently held two wrong beliefs -- that one source has exactly one file,
and that an absolute path is part of what a source *is*.  Both break the moment the
same book sits on two drives, and both survive a relocation only by accident.

Rules this module enforces, each of them checked by
``tests/regression_rc1/test_rc1_l2_*.py``:

* the same SHA256 in two libraries is ONE blob with TWO locations, and recognising
  the second copy never deletes a byte (dedup is a logical act);
* different bytes are different blobs even when the filename matches -- editions
  are not deduplicated on titles;
* an OFFLINE copy is not a DELETED source: when nothing is reachable the answer is
  CONTENT_OFFLINE, and availability is *measured*, not taken from the stored word;
* a read-only library may be indexed, read and deduped, but every write into it is
  a named refusal, and an explicit read-only target is never silently re-pointed at
  a writable library;
* a relative path is stored relative: absolute, empty, or ``..``-escaping paths are
  refused by name, and containment is resolved-path ancestry across *all* registered
  libraries, so ``vault2`` is not accepted as inside ``vault``.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import select

from hcis.domain import models_ext
from hcis.domain.models import SourceVersion
from hcis.storage.libraries import (WRITABLE_STATUSES, Library, LibraryRegistry, _to_path,
                                    current_project_id)
# one containment function for the whole storage layer -- RC1-STO-6 and L2.8 must never
# disagree about what "inside a root" means
from hcis.storage.path_policy import path_within

CONTENT_BLOB_SHA = re.compile(r"^[0-9a-fA-F]{64}$")
ORIGINAL_LIBRARY_ROLES = models_ext.ORIGINAL_LIBRARY_ROLES
LOCATION_STATUSES = models_ext.LOCATION_STATUSES
# A read-only library is perfectly readable; these are the statuses whose bytes we
# may open.  OFFLINE / UNAVAILABLE are *not* failures of the source -- they are an
# unmounted volume, and the evidence still exists.
READABLE_STATUSES = ("ONLINE", "READ_ONLY", "DEGRADED")
_STATUS_RANK = {"ONLINE": 0, "DEGRADED": 1, "READ_ONLY": 2, "OFFLINE": 3, "UNAVAILABLE": 4}

JUNCTION_PROBE_DIR_ENV = "HCIS_L2_JUNCTION_PROBE_DIR"


class BlobError(RuntimeError):
    """A storage rule was about to be broken.  The message always starts with the
    named code so a caller (and a log reader) can tell *which* rule fired."""

    def __init__(self, code: str, detail: Any = "", *, resolution: dict | None = None):
        super().__init__(f"{code}:{detail}" if detail else code)
        self.code = code
        self.detail = detail
        # what the resolver actually measured before refusing, so a caller reports
        # facts about the library instead of guessing whether the source still exists
        self.resolution = resolution


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _norm(path: Any) -> str:
    """Case/separator-normalised string for comparing paths on Windows."""
    return os.path.normcase(str(Path(path).resolve(strict=False)))


def _canonical_relative(relative_path: Any) -> str:
    """Validate-and-normalise a stored locator.  Everything here is deliberately
    loud: a silent ``..`` collapse would be the exact bug L2.8 forbids."""
    raw = str(relative_path or "")
    if not raw.strip():
        raise BlobError("LOCATION_EMPTY_PATH", "relative_path must not be blank")
    if raw.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", raw):
        raise BlobError("LOCATION_ABSOLUTE_PATH",
                        f"store the path relative to the library root, got: {raw}")
    parts = [p for p in raw.replace("\\", "/").split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        raise BlobError("LOCATION_UNSAFE_PATH", f"path escapes the library: {raw}")
    if not parts:
        raise BlobError("LOCATION_EMPTY_PATH", f"path has no components after cleaning: {raw}")
    return "/".join(parts)


class VaultRegistry:
    """Blob + location bookkeeping over the library registry."""

    def __init__(self, session, libraries: LibraryRegistry | None = None):
        self.session = session
        self.libraries = libraries or LibraryRegistry(session)

    # ------------------------------------------------------------------ blobs
    def register_blob(self, *, sha256: str, byte_size: int, media_type: str | None = None,
                      origin: str = "USER_SUPPLIED_FILE") -> dict:
        """Idempotent by digest: identical bytes never mint a second blob."""
        if not CONTENT_BLOB_SHA.match(str(sha256 or "")):
            raise BlobError("BLOB_SHA_INVALID", f"not a 64-hex-digit sha256: {sha256!r}")
        if not isinstance(byte_size, int) or byte_size < 0:
            raise BlobError("BLOB_SIZE_INVALID", f"byte_size must be a non-negative int: "
                                                 f"{byte_size!r}")
        digest = str(sha256).lower()
        existing = self.session.scalar(select(models_ext.ContentBlob)
                                       .where(models_ext.ContentBlob.sha256 == digest))
        if existing is not None:
            return self._blob_dict(existing, created=False)
        blob = models_ext.ContentBlob(blob_id=str(uuid.uuid4()), sha256=digest,
                                     byte_size=byte_size, media_type=media_type, origin=origin)
        self.session.add(blob)
        self.session.flush()
        return self._blob_dict(blob, created=True)

    def blob_for_sha(self, sha256: str) -> dict | None:
        row = self.session.scalar(select(models_ext.ContentBlob)
                                  .where(models_ext.ContentBlob.sha256 == str(sha256).lower()))
        return self._blob_dict(row, created=False) if row is not None else None

    @staticmethod
    def _blob_dict(row, *, created: bool) -> dict:
        return {"blob_id": row.blob_id, "sha256": row.sha256, "byte_size": row.byte_size,
                "media_type": row.media_type, "origin": row.origin, "created": created}

    # --------------------------------------------------------------- locations
    def add_location(self, *, blob_id: str, library_id: str, relative_path: str,
                     availability_status: str = "ONLINE") -> dict:
        """Register where a blob physically sits.  This is a *logical* act: it never
        writes, moves or deletes bytes, so it is legal on a read-only library."""
        blob = self.session.get(models_ext.ContentBlob, blob_id)
        if blob is None:
            raise BlobError("BLOB_NOT_FOUND", blob_id)
        if availability_status not in LOCATION_STATUSES:
            raise BlobError("LOCATION_STATUS_INVALID",
                            f"allowed={LOCATION_STATUSES}, got {availability_status!r}")
        lib = self.libraries.get(library_id)
        if lib is None:
            raise BlobError("LIBRARY_NOT_FOUND", library_id)
        if lib.library_type not in ORIGINAL_LIBRARY_ROLES:
            raise BlobError("LIBRARY_TYPE_INVALID",
                            f"{lib.library_id} is {lib.library_type}; original source bytes "
                            f"may only live in {'/'.join(ORIGINAL_LIBRARY_ROLES)} libraries")
        rel = _canonical_relative(relative_path)

        occupant = self.session.scalar(
            select(models_ext.ContentBlobLocation)
            .where(models_ext.ContentBlobLocation.library_id == lib.library_id,
                   models_ext.ContentBlobLocation.relative_path == rel))
        if occupant is not None and occupant.blob_id != blob.blob_id:
            raise BlobError("IMMUTABLE_ORIGINAL_OCCUPIED",
                            f"{lib.library_id}:{rel} already holds a different blob "
                            f"({occupant.blob_id}); vault originals are never replaced")
        if occupant is not None:
            return self._location_dict(occupant, lib, created=False,
                                       note="ALREADY_REGISTERED")
        row = models_ext.ContentBlobLocation(location_id=str(uuid.uuid4()), blob_id=blob.blob_id,
                                            library_id=lib.library_id, relative_path=rel,
                                            availability_status=availability_status,
                                            read_only=bool(lib.read_only),
                                            last_verified_at=_now())
        self.session.add(row)
        self.session.flush()
        return self._location_dict(row, lib, created=True, note="LOGICAL_RECOGNITION_ONLY")

    def materialize_location(self, *, blob_id: str, library_id: str, relative_path: str,
                             payload: bytes | None = None,
                             source_file: Any = None) -> dict:
        """Put bytes on disk in a library and register the location.  A read-only
        library is a refusal, not a redirect -- no fallback to another library here."""
        lib = self.libraries.get(library_id)
        if lib is None:
            raise BlobError("LIBRARY_NOT_FOUND", library_id)
        if lib.read_only or lib.status == "READ_ONLY":
            raise BlobError("LIBRARY_READ_ONLY",
                            f"{library_id} is mounted read-only; refusing to write vault "
                            f"originals there (no fallback to another library)")
        if lib.status not in WRITABLE_STATUSES:
            raise BlobError("LIBRARY_NOT_WRITABLE", f"{library_id} status={lib.status}")
        blob = self.session.get(models_ext.ContentBlob, blob_id)
        if blob is None:
            raise BlobError("BLOB_NOT_FOUND", blob_id)
        rel = _canonical_relative(relative_path)
        target = Path(lib.root_path) / rel
        resolved_root, resolved_target = Path(lib.root_path).resolve(strict=False), \
            target.resolve(strict=False)
        if resolved_root != resolved_target and resolved_root not in resolved_target.parents:
            raise BlobError("LOCATION_UNSAFE_PATH", f"{rel} escapes {lib.root_path}")
        digest = hashlib.sha256(payload).hexdigest() if payload is not None else None
        if target.exists():
            actual = hashlib.sha256(target.read_bytes()).hexdigest()
            if digest is not None and actual != digest:
                raise BlobError("IMMUTABLE_ORIGINAL_OCCUPIED",
                                f"{lib.library_id}:{rel} holds different bytes "
                                f"(actual={actual[:12]} expected={digest[:12]})")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            staging = target.with_name(target.name + ".staging")
            if source_file is not None:
                shutil.copyfile(str(source_file), staging)
            elif payload is not None:
                staging.write_bytes(payload)
            else:
                raise BlobError("MATERIALIZE_REQUIRES_BYTES", "give payload or source_file")
            written = hashlib.sha256(staging.read_bytes()).hexdigest()
            if written != blob.sha256:
                staging.unlink(missing_ok=True)
                raise BlobError("MATERIALIZE_CHECKSUM_MISMATCH",
                                f"staged bytes hash to {written}, blob says {blob.sha256}")
            staging.replace(target)
        return self.add_location(blob_id=blob_id, library_id=library_id, relative_path=rel)

    def locations_for(self, blob_id: str) -> list[dict]:
        rows = self.session.scalars(select(models_ext.ContentBlobLocation)
                                    .where(models_ext.ContentBlobLocation.blob_id == blob_id)
                                    .order_by(models_ext.ContentBlobLocation.created_at)).all()
        out = []
        for row in rows:
            lib = self.libraries.get(row.library_id)
            out.append(self._location_dict(row, lib, created=False, note=None))
        return out

    def _location_dict(self, row, lib: Library | None, *, created: bool,
                       note: str | None) -> dict:
        root = Path(lib.root_path) if lib else None
        absolute = str(root / row.relative_path) if root else None
        payload = {"location_id": row.location_id, "blob_id": row.blob_id,
                   "library_id": row.library_id, "relative_path": row.relative_path,
                   "absolute_path": absolute,
                   "availability_status": row.availability_status,
                   "read_only": bool(row.read_only),
                   "library_read_only": bool(lib.read_only) if lib else None,
                   "library_status": lib.status if lib else "LIBRARY_NOT_FOUND",
                   "created": created, "physical_copies_removed": 0}
        if note:
            payload["dedup_action"] = note
        return payload

    # ------------------------------------------------------------- readability
    def resolve_readable(self, *, sha256: str | None = None, blob_id: str | None = None) -> dict:
        """Pick a reachable copy, or say CONTENT_OFFLINE.  Never say 'deleted'.

        Availability is *measured* against the filesystem: a location still stamped
        ONLINE whose file is gone is offline, and that disagreement is reported
        rather than hidden, because a stale status word is the same class of lie as
        a stale path.
        """
        blob = None
        if blob_id:
            blob = self.session.get(models_ext.ContentBlob, blob_id)
        elif sha256:
            blob = self.session.scalar(select(models_ext.ContentBlob)
                                        .where(models_ext.ContentBlob.sha256
                                               == str(sha256).lower()))
        if blob is None:
            return {"status": "NO_BLOB", "source_present": False, "reason":
                    "BLOB_NOT_FOUND: no content blob is recorded for those bytes"}
        rows = self.session.scalars(select(models_ext.ContentBlobLocation)
                                    .where(models_ext.ContentBlobLocation.blob_id
                                           == blob.blob_id)).all()
        if not rows:
            return {"status": "NO_LOCATION", "source_present": True, "blob_id": blob.blob_id,
                    "sha256": blob.sha256, "location_count": 0,
                    "reason": "NO_LOCATION: the blob is known but no library holds a copy",
                    "not_deleted_evidence": True}
        skipped, candidates = [], []
        disagreements = 0
        for row in rows:
            lib = self.libraries.get(row.library_id)
            info = self._location_dict(row, lib, created=False, note=None)
            if lib is None:
                skipped.append({**info, "reason": "LIBRARY_NOT_FOUND"})
                continue
            root_exists = Path(lib.root_path).exists()
            file_exists = Path(info["absolute_path"]).is_file() if info["absolute_path"] else False
            measured = "ONLINE" if (root_exists and file_exists
                                   and lib.status in READABLE_STATUSES) else "UNREADABLE"
            if row.availability_status == "ONLINE" and measured != "ONLINE":
                disagreements += 1
                skipped.append({**info, "reason": f"STATUS_STALE:{lib.status}",
                                "root_exists": root_exists, "file_exists": file_exists})
                continue
            if measured == "ONLINE":
                candidates.append((0 if lib.status == "ONLINE" else 1,
                                   -int(lib.priority or 0), info))
            else:
                skipped.append({**info, "reason": f"LIBRARY_{lib.status}",
                                "root_exists": root_exists, "file_exists": file_exists})
        base = {"status": "CONTENT_OFFLINE", "source_present": True, "blob_id": blob.blob_id,
                "sha256": blob.sha256, "location_count": len(rows), "skipped": skipped,
                "stored_vs_measured_disagreements": disagreements,
                "not_deleted_evidence": True,
                "reason": "CONTENT_OFFLINE: the bytes are recorded in "
                          f"{len(rows)} library location(s) but none is reachable now; "
                          "this is an unmounted or unreadable library, NOT deleted evidence"}
        if not candidates:
            return base
        candidates.sort(key=lambda item: item[:2])
        chosen = candidates[0][2]
        return {"status": "ONLINE", "source_present": True, "blob_id": blob.blob_id,
                "sha256": blob.sha256, "location_count": len(rows),
                "absolute_path": chosen["absolute_path"], "library_id": chosen["library_id"],
                "relative_path": chosen["relative_path"], "location_id": chosen["location_id"],
                "library_status": chosen["library_status"],
                "skipped": skipped, "stored_vs_measured_disagreements": disagreements}

    # ------------------------------------------------------------ source bytes
    def bytes_path(self, version: Any, *, require_readable: bool = True) -> tuple[Path, dict]:
        """The one way the product gets at a SourceVersion's original bytes.

        Resolution order is the L2.1 contract: SourceVersion -> ContentBlob ->
        PhysicalLocation -> Library Registry -> measured-available bytes.  A
        version's ``immutable_path`` column is consulted only for a row that
        predates the blob tables, and the returned evidence says so in that case,
        so a caller can never mistake the legacy column for the authority.
        """
        digest = getattr(version, "sha256", None)
        if not digest:
            digest = self.session.scalar(select(SourceVersion.sha256)
                                         .where(SourceVersion.id == str(version)))
        if not digest:
            raise BlobError("SOURCE_VERSION_NOT_FOUND",
                            f"no SourceVersion is recorded for {version!r}")
        resolved = self.resolve_readable(sha256=str(digest).lower())
        if resolved["status"] == "ONLINE":
            return (Path(resolved["absolute_path"]),
                    {"resolved_via": "BLOB_LOCATION", "sha256": resolved["sha256"],
                     "blob_id": resolved["blob_id"], "library_id": resolved["library_id"],
                     "relative_path": resolved["relative_path"],
                     "location_id": resolved["location_id"],
                     "location_count": resolved["location_count"],
                     "library_status": resolved["library_status"]})
        if resolved["status"] == "NO_BLOB":
            # L2.1-LEGACY-READER: pre-L2.1 row, no blob exists for these bytes, so the
            # recorded column is the only surviving fact.  The payload says authoritative: False.
            legacy = str(getattr(version, "immutable_path", "") or "").strip()
            if not legacy:
                raise BlobError("NO_BLOB_AND_NO_LEGACY_PATH",
                                f"digest {digest} has no content blob and version "
                                f"{getattr(version, 'id', version)} records no legacy path",
                                resolution=resolved)
            inside = self.contained_in_any_library(legacy)
            return (Path(legacy),
                    {"resolved_via": "LEGACY_IMMUTABLE_PATH", "sha256": str(digest).lower(),
                     "reason": "pre-L2.1 row: no content blob was ever recorded for these bytes",
                     "legacy_path": legacy,
                     "inside_registered_library": inside.get("inside", False),
                     "legacy_library_id": inside.get("library_id"),
                     "authoritative": False})
        if resolved["status"] == "NO_LOCATION":
            # A blob with zero location rows is the L2.11 shape: bytes were ingested
            # while no registered library covered them (LEGACY_LOCATION_UNRESOLVED).
            # Read the recorded path only when the registry genuinely has no opinion --
            # if a *registered* library covers it, the absence of a row is a deliberate
            # detach, and a detached copy must not be resurrected by a stale column.
            legacy = str(getattr(version, "immutable_path", "") or "").strip()
            if legacy and Path(legacy).is_file() \
                    and not self.contained_in_any_library(legacy)["inside"]:
                return (Path(legacy),
                        {"resolved_via": "LEGACY_IMMUTABLE_PATH", "sha256": str(digest).lower(),
                         "blob_id": resolved.get("blob_id"), "location_count": 0,
                         "reason": "NO_LOCATION_RECORDED: the library registry holds no "
                                   "location for these bytes; the version's recorded path "
                                   "is used as compatibility metadata, not as authority",
                         "legacy_path": legacy, "inside_registered_library": False,
                         "authoritative": False})
        if require_readable:
            raise BlobError(resolved["status"],
                            resolved.get("reason")
                            or f"bytes for digest {digest} are not reachable",
                            resolution=resolved)
        return Path(""), {"resolved_via": "NONE", "sha256": str(digest).lower(),
                          "status": resolved["status"], **{
                              k: resolved[k] for k in
                              ("location_count", "skipped", "not_deleted_evidence",
                               "source_present", "reason", "blob_id") if k in resolved}}

    # -------------------------------------------------------------- containment
    def contained_in_any_library(self, candidate: Any,
                                roles: Iterable[str] = ORIGINAL_LIBRARY_ROLES) -> dict:
        """Is this path inside a registered library?  Resolved ancestry, all roots,
        fail closed -- ``<root>_2`` must not read as inside ``<root>``."""
        target = Path(str(candidate))
        try:
            resolved = target.resolve(strict=False)
        except OSError as exc:
            return {"inside": False, "verdict": "NOT_MEASURED",
                    "reason": f"RESOLVE_FAILED:{type(exc).__name__}:{exc}", "path": str(target)}
        normalised = os.path.normcase(str(resolved))
        for lib in self.libraries.list():
            if lib.library_type not in tuple(roles):
                continue
            try:
                root_resolved = os.path.normcase(str(Path(lib.root_path).resolve(strict=False)))
            except OSError:
                continue
            if normalised == root_resolved:
                return {"inside": True, "verdict": "MEASURED", "library_id": lib.library_id,
                        "reason": "IS_LIBRARY_ROOT", "path": str(resolved)}
            if path_within(resolved, lib.root_path):
                rel = str(resolved)[len(str(Path(lib.root_path))):].lstrip("\\/").replace("\\", "/")
                return {"inside": True, "verdict": "MEASURED", "library_id": lib.library_id,
                        "relative_path": rel, "reason": "INSIDE_LIBRARY",
                        "path": str(resolved)}
        return {"inside": False, "verdict": "MEASURED",
                "reason": f"OUTSIDE_ALL_LIBRARIES:{len(self.libraries.list())} registered "
                          f"root(s) checked, none is an ancestor of the path",
                "path": str(resolved)}

    def junction_case_measurable(self) -> bool:
        """Can this machine create a link at all?  If it cannot, symlink/junction
        containment is NOT_MEASURED and must not be reported as PASS."""
        probe_dir = os.environ.get(JUNCTION_PROBE_DIR_ENV)
        if not probe_dir:
            writable = next((l for l in self.libraries.list()
                             if not l.read_only and Path(l.root_path).is_dir()), None)
            if writable is None:
                return False
            probe_dir = writable.root_path
        probe = Path(probe_dir) / ".hcis_junction_probe"
        try:
            probe.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(str(probe.parent / "hcis_link_target_absent"), str(probe),
                       target_is_directory=False)
            probe.unlink(missing_ok=True)
            return True
        except (OSError, NotImplementedError):
            probe.unlink(missing_ok=True) if probe.exists() else None
            return False

    # ------------------------------------------------------------ write targets
    def pick_write_library(self, *, explicit_library_id: str | None = None,
                          project_id: str | None = None) -> dict:
        """Where new originals may be written.  An explicit target is honoured or
        refused -- never re-pointed somewhere more convenient."""
        if explicit_library_id:
            lib = self.libraries.get(explicit_library_id)
            if lib is None:
                raise BlobError("LIBRARY_NOT_FOUND", explicit_library_id)
            if lib.library_type not in ORIGINAL_LIBRARY_ROLES:
                raise BlobError("LIBRARY_TYPE_INVALID",
                                f"{explicit_library_id} is {lib.library_type}")
            if lib.read_only or lib.status == "READ_ONLY":
                raise BlobError("LIBRARY_READ_ONLY",
                                f"{explicit_library_id} was named as the write target and is "
                                f"read-only; refusing to substitute another library")
            if lib.status not in WRITABLE_STATUSES:
                raise BlobError("LIBRARY_NOT_WRITABLE", f"{explicit_library_id} "
                                                        f"status={lib.status}")
            return {"library_id": lib.library_id, "root_path": str(lib.root_path),
                    "selected_by": "EXPLICIT"}
        for lib in sorted(self.libraries.list("SOURCE"),
                         key=lambda l: -int(l.priority or 0)):
            if lib.read_only or lib.status not in WRITABLE_STATUSES:
                continue
            if not Path(lib.root_path).exists():
                continue
            return {"library_id": lib.library_id, "root_path": str(lib.root_path),
                    "selected_by": "PROJECT_DEFAULT_SOURCE"}
        primary = self.libraries._writable_primary(project_id or current_project_id())
        if primary is not None:
            return {"library_id": primary.library_id, "root_path": str(primary.root_path),
                    "selected_by": "PRIMARY"}
        raise BlobError("LIBRARY_TARGET_UNRESOLVED",
                        "no writable SOURCE library and no writable PRIMARY; refusing to "
                        "fall back to the user's home, %APPDATA% or the system drive")

    # ------------------------------------------------------------- the five deletes
    def detach(self, location_id: str) -> dict:
        """Forget one copy.  Touches no bytes and no other copy, and the blob stays
        known as long as any location or version remains."""
        row = self.session.get(models_ext.ContentBlobLocation, location_id)
        if row is None:
            raise BlobError("LOCATION_NOT_FOUND", location_id)
        blob_id, library_id, rel = row.blob_id, row.library_id, row.relative_path
        siblings = len([l for l in self.locations_for(blob_id)])
        self.session.delete(row)
        self.session.flush()
        blob = self.session.get(models_ext.ContentBlob, blob_id)
        return {"detached": True, "location_id": location_id, "library_id": library_id,
                "relative_path": rel, "blob_still_present": blob is not None,
                "locations_before": siblings, "locations_after": siblings - 1,
                "bytes_removed": 0, "version_rows_removed": 0}

    def delete_physical_bytes(self, path: Any) -> dict:
        """Remove one file, and only a file that is inside a registered library and
        is not the last reachable copy of a still-referenced original."""
        verdict = self.contained_in_any_library(path)
        if not verdict["inside"]:
            raise BlobError("DELETE_OUTSIDE_LIBRARY",
                            f"refusing to unlink a path that is not inside any registered "
                            f"library: {path}")
        target = Path(verdict.get("path") or path)
        blob = self.session.scalar(select(models_ext.ContentBlob)
                                   .where(models_ext.ContentBlob.blob_id.in_(
                                       select(models_ext.ContentBlobLocation.blob_id).where(
                                           models_ext.ContentBlobLocation.library_id
                                           == verdict["library_id"],
                                           models_ext.ContentBlobLocation.relative_path
                                           == verdict["relative_path"]))))
        if blob is not None:
            remaining = [l for l in self.locations_for(blob.blob_id)
                         if l["library_id"] != verdict["library_id"]
                         or l["relative_path"] != verdict["relative_path"]]
            referenced = self.session.scalar(select(SourceVersion)
                                             .where(SourceVersion.sha256 == blob.sha256))
            if referenced is not None and not remaining:
                raise BlobError("LAST_PHYSICAL_COPY_OF_A_REFERENCED_SOURCE",
                                f"sha256={blob.sha256} is still a source original and this "
                                f"is its only registered copy; detach or re-home first")
        if not target.is_file():
            return {"removed": False, "reason": "FILE_ABSENT", "path": str(target)}
        target.unlink()
        return {"removed": True, "path": str(target), "library_id": verdict["library_id"],
                "relative_path": verdict["relative_path"], "blob_metadata_removed": False,
                "version_rows_removed": 0}

    def remove_blob(self, blob_id: str) -> dict:
        """Drop byte metadata.  Refused while a SourceVersion still identifies those
        bytes -- the logical record outranks the bookkeeping row."""
        blob = self.session.get(models_ext.ContentBlob, blob_id)
        if blob is None:
            raise BlobError("BLOB_NOT_FOUND", blob_id)
        referencing = self.session.scalars(select(SourceVersion)
                                           .where(SourceVersion.sha256 == blob.sha256)).all()
        if referencing:
            raise BlobError("BLOB_STILL_REFERENCED",
                            f"{len(referencing)} source version(s) still identify sha256="
                            f"{blob.sha256}: "
                            f"{[v.id for v in referencing][:3]}; remove them explicitly first")
        locations = self.locations_for(blob_id)
        self.session.query(models_ext.ContentBlobLocation).filter(
            models_ext.ContentBlobLocation.blob_id == blob_id).delete()
        self.session.delete(blob)
        self.session.flush()
        return {"removed": True, "blob_id": blob_id, "locations_removed": len(locations),
                "bytes_removed": 0, "version_rows_removed": 0}

    # ----------------------------------------------------- projection consistency
    def projection_agreement(self) -> dict:
        """``source_versions.immutable_path`` is a derived projection now.  Two
        representations of one fact must be checked against each other, not trusted:
        a version whose recorded path disagrees with its primary location is a bug
        that would otherwise only surface as a confusing 404."""
        mismatches, unlocated, checked = [], [], 0
        for version in self.session.scalars(select(SourceVersion)).all():
            checked += 1
            blob = self.session.scalar(select(models_ext.ContentBlob)
                                        .where(models_ext.ContentBlob.sha256 == version.sha256))
            if blob is None:
                unlocated.append({"version_id": version.id,
                                  "reason": "NO_BLOB_FOR_SHA: the byte identity was never "
                                            "registered (pre-L2 row)"})
                continue
            locations = self.locations_for(blob.blob_id)
            if not locations:
                unlocated.append({"version_id": version.id, "blob_id": blob.blob_id,
                                  "reason": "NO_LOCATION: blob known, no library copy"})
                continue
            derived = locations[0]["absolute_path"]
            if _norm(derived) != _norm(version.immutable_path):
                mismatches.append({"version_id": version.id, "blob_id": blob.blob_id,
                                   "recorded": str(version.immutable_path),
                                   "derived_from_location": str(derived),
                                   "reason": "PROJECTION_MISMATCH"})
        return {"versions_checked": checked, "mismatches": mismatches,
                "unlocated": unlocated, "status": "PASS" if not mismatches else "FAIL"}

    def import_legacy(self) -> dict:
        """Give pre-L2 rows a blob and a location -- but only where the evidence
        supports it.  A path that lives in no registered library is reported as
        LEGACY_LOCATION_UNRESOLVED; inventing a library would fabricate provenance."""
        rows, unresolved, resolved_count, guessed = [], 0, 0, 0
        for version in self.session.scalars(select(SourceVersion)).all():
            blob = self.register_blob(sha256=version.sha256,
                                     byte_size=int((version.metadata_json or {})
                                                   .get("size_bytes") or 0),
                                     media_type=version.mime_type,
                                     origin="IMPORTED_FROM_LOCKED_ROW")
            home = self.contained_in_any_library(version.immutable_path)
            if not home["inside"]:
                unresolved += 1
                rows.append({"version_id": version.id, "path": str(version.immutable_path),
                             "reason": "LEGACY_LOCATION_UNRESOLVED: the recorded path is "
                                       "inside no registered library; nothing was guessed"})
                continue
            existing = [l for l in self.locations_for(blob["blob_id"])
                        if l["library_id"] == home["library_id"]]
            if existing:
                resolved_count += 1
                continue
            self.add_location(blob_id=blob["blob_id"], library_id=home["library_id"],
                             relative_path=home["relative_path"])
            resolved_count += 1
            rows.append({"version_id": version.id, "library_id": home["library_id"],
                         "relative_path": home["relative_path"], "reason": "LOCATED"})
        return {"versions": len(rows) and len(list(self.session.scalars(
            select(SourceVersion)).all())), "resolved": resolved_count,
            "unresolved": unresolved, "guessed": guessed, "rows": rows}

    def snapshot(self) -> dict:
        blobs = self.session.scalars(select(models_ext.ContentBlob)).all()
        locations = self.session.scalars(select(models_ext.ContentBlobLocation)).all()
        versions = self.session.scalars(select(SourceVersion)).all()
        grouped: dict[str, list] = {}
        for row in locations:
            grouped.setdefault(row.blob_id, []).append(row)
        cross = {k: v for k, v in grouped.items()
                 if len({x.library_id for x in v}) > 1}
        offline = [r for r in locations
                   if self.libraries.get(r.library_id) is None
                   or self.libraries.get(r.library_id).status in ("OFFLINE", "UNAVAILABLE")]
        readonly = [r for r in locations
                    if self.libraries.get(r.library_id) is not None
                    and self.libraries.get(r.library_id).read_only]
        return {"logical_sources": len(set(v.source_id for v in versions)),
                "source_versions": len(versions), "content_blobs": len(blobs),
                "physical_locations": len(locations),
                "cross_library_duplicate_groups": len(cross),
                "locations_in_read_only_libraries": len(readonly),
                "offline_locations": len(offline),
                "orphan_blobs_without_location": len([b for b in blobs if not grouped.get(b.blob_id)]),
                "orphan_blobs_with_location_but_no_version": len(
                    [b for b in blobs if grouped.get(b.blob_id)
                     and not any(v.sha256 == b.sha256 for v in versions)])}
