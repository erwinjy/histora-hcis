"""Source library, vault ingest and the evidence-first reader (Gates G2/G3/G16)."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.api.deps import get_session
from hcis.core.enums import PrivacyClass
from hcis.core.enums_ext import TextLayerType
from hcis.domain.models import (Claim, HistoricalDate, HistoricalQuantity, Observation, Segment, Source,
                                SourceCriticismProfile, SourceLocation, SourceRelation, SourceVersion,
                                TextLayer, TextualVariant)
from hcis.services.source_vault import SourceVaultService
from hcis.services.structure import StructureService

router = APIRouter(prefix="/api/sources", tags=["sources"])

_READABLE = (".txt", ".md", ".pdf", ".csv", ".tsv", ".xlsx", ".xlsm", ".png", ".jpg", ".jpeg",
             ".tif", ".tiff", ".bmp", ".webp", ".html", ".htm", ".json", ".xml")

# L2.1-LEGACY-READER: the three reads of ``version.immutable_path`` in this module put the
# recorded column into list/detail responses as compatibility metadata (the reader UI still
# shows it).  None of them locates bytes: byte resolution is
# ``VaultRegistry.bytes_path(version)`` -- SourceVersion -> ContentBlob -> PhysicalLocation
# -> library registry -- and the legacy column is only consulted inside that resolver, for
# rows that predate the blob tables.


@router.post("/import")
def import_source(request: dict, session: Session = Depends(get_session)):
    """Import one file from a path the caller named -- only if that path is permitted.

    RC1-STO-6: ``path`` is checked *before* anything touches the filesystem, so a request
    for ``C:\\Users\\...\\secret`` or ``D:\\Windows\\win.ini`` is refused with
    ``SOURCE_IMPORT_PATH_NOT_ALLOWED`` and never becomes a read.  The accepted roots are a
    registered PRIMARY/SOURCE library, the authorised Acquisition staging area, or an
    explicitly trusted import directory -- see ``hcis/storage/path_policy.py``.
    """
    from hcis.storage.path_policy import ImportPathError, evaluate_import_path

    raw_path = (request or {}).get("path")
    if not raw_path:
        raise HTTPException(422, detail={"code": "PATH_REQUIRED"})
    try:
        located = evaluate_import_path(raw_path, session)
    except ImportPathError as exc:
        # no resolved path in the body: the refusal names the category, not the location
        raise HTTPException(403, detail={"code": exc.code, "reason": exc.reason,
                                         **exc.detail}) from exc
    path = Path(located["path"])
    if not path.exists() or not path.is_file():
        raise HTTPException(404, detail={"code": "SOURCE_FILE_NOT_FOUND",
                                         "root_kind": located["root_kind"]})
    if path.suffix.lower() not in _READABLE:
        raise HTTPException(422, detail={"code": "UNSUPPORTED_FORMAT", "suffix": path.suffix})
    vault = SourceVaultService(session)
    outcome = vault.ingest(path, local_only=bool(request.get("local_only")),
                           privacy_class=request.get("privacy_class"),
                           source_type=request.get("source_type"), language=request.get("language"),
                           title=request.get("title"), edition=request.get("edition"),
                           license_value=request.get("license"),
                           provenance=request.get("provenance"), metadata=request.get("metadata"))
    return {"source_id": outcome["source_id"], "source_version_id": outcome["source_version_id"],
            "sha256": outcome["sha256"], "deduplicated": outcome["deduplicated"],
            "vault_path": outcome["vault_path"], "privacy_class": outcome["privacy_class"],
            "import_root_kind": located["root_kind"], "import_library_id": located["library_id"],
            "import_relative_path": located["relative_path"]}


@router.get("")
def list_sources(limit: int = 200, session: Session = Depends(get_session)):
    rows = session.scalars(select(SourceVersion).order_by(SourceVersion.created_at.desc()).limit(limit)).all()
    out = []
    for version in rows:
        source = session.get(Source, version.source_id)
        segments = session.query(Segment).join(SourceLocation,
                                               SourceLocation.id == Segment.source_location_id).filter(
            SourceLocation.source_version_id == version.id).count()
        claims = session.query(Claim).join(SourceLocation,
                                           SourceLocation.id == Claim.source_location_id).filter(
            SourceLocation.source_version_id == version.id).count()
        observations = session.query(Observation).join(
            SourceLocation, SourceLocation.id == Observation.source_location_id).filter(
            SourceLocation.source_version_id == version.id).count()
        criticism = session.scalars(select(SourceCriticismProfile).where(
            SourceCriticismProfile.source_version_id == version.id)).first()
        out.append({"source_id": version.source_id, "source_version_id": version.id,
                    "title": source.canonical_title if source else None,
                    "source_type": source.source_type if source else None,
                    "language": version.language if hasattr(version, "language") else
                    (source.language if source else None),
                    "filename": version.filename, "sha256": version.sha256,
                    "privacy_class": version.privacy_class, "edition": version.edition,
                    "license": version.license, "immutable_path": version.immutable_path,
                    "created_at": version.created_at.isoformat() if version.created_at else None,
                    "counts": {"segments": segments, "claims": claims, "observations": observations},
                    "authenticity_status": criticism.authenticity_status if criticism else "NOT_ASSESSED",
                    "independence_status": criticism.independence_status if criticism else "UNKNOWN"})
    return {"sources": out, "count": len(out)}


@router.get("/{source_id}")
def source_detail(source_id: str, session: Session = Depends(get_session)):
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(404, detail={"code": "SOURCE_NOT_FOUND", "source_id": source_id})
    versions = session.scalars(select(SourceVersion).where(SourceVersion.source_id == source_id)).all()
    return {"source": {"id": source.id, "title": source.canonical_title, "type": source.source_type,
                       "language": source.language},
            "versions": [{"id": v.id, "sha256": v.sha256, "filename": v.filename,
                          "privacy_class": v.privacy_class, "edition": v.edition,
                          "metadata": v.metadata_json} for v in versions]}


@router.get("/versions/{source_version_id}")
def version_detail(source_version_id: str, session: Session = Depends(get_session)):
    version = session.get(SourceVersion, source_version_id)
    if version is None:
        raise HTTPException(404, detail={"code": "SOURCE_VERSION_NOT_FOUND"})
    return {"id": version.id, "source_id": version.source_id, "sha256": version.sha256,
            "filename": version.filename, "immutable_path": version.immutable_path,
            "mime_type": version.mime_type, "privacy_class": version.privacy_class,
            "edition": version.edition, "license": version.license,
            "metadata": version.metadata_json,
            "relations": [{"id": r.id, "from": r.from_source_version_id, "to": r.to_source_version_id,
                           "type": r.relation_type, "status": r.status, "confidence": r.confidence}
                          for r in session.scalars(select(SourceRelation).where(
                              (SourceRelation.from_source_version_id == source_version_id) |
                              (SourceRelation.to_source_version_id == source_version_id))).all()]}


@router.get("/{source_version_id}/reader")
def reader(source_version_id: str, page: int | None = None, layer_id: str | None = None,
           session: Session = Depends(get_session)):
    """Everything a reader needs to reach the original evidence for what is on
    screen, in one call (Gate G16)."""
    version = session.get(SourceVersion, source_version_id)
    if version is None:
        raise HTTPException(404, detail={"code": "SOURCE_VERSION_NOT_FOUND"})
    location_stmt = select(SourceLocation).where(SourceLocation.source_version_id == source_version_id)
    if page is not None:
        location_stmt = location_stmt.where(SourceLocation.page == page)
    locations = session.scalars(location_stmt).all()
    location_ids = [loc.id for loc in locations]
    layers = session.scalars(select(TextLayer).where(TextLayer.source_location_id.in_(location_ids))).all() \
        if location_ids else []
    if layer_id:
        layers = [l for l in layers if l.id == layer_id]
    segments = session.scalars(select(Segment).where(Segment.source_location_id.in_(location_ids)).order_by(
        Segment.id)).all() if location_ids else []
    claims = session.scalars(select(Claim).where(Claim.source_location_id.in_(location_ids))).all() \
        if location_ids else []
    variants = session.scalars(select(TextualVariant).where(
        TextualVariant.source_location_id.in_(location_ids))).all() if location_ids else []
    dates = session.scalars(select(HistoricalDate).where(
        HistoricalDate.source_location_id.in_(location_ids))).all() if location_ids else []
    quantities = session.scalars(select(HistoricalQuantity).where(
        HistoricalQuantity.source_location_id.in_(location_ids))).all() if location_ids else []
    criticism = session.scalars(select(SourceCriticismProfile).where(
        SourceCriticismProfile.source_version_id == source_version_id)).first()
    from hcis.services.genealogy import GenealogyService
    independence = GenealogyService(session).report()
    return {
        "version": {"id": version.id, "sha256": version.sha256, "filename": version.filename,
                    "edition": version.edition, "privacy_class": version.privacy_class,
                    "license": version.license, "metadata": version.metadata_json},
        "page_image": _page_image(version, page),
        "layers": [{"id": l.id, "type": l.layer_type, "language": l.language, "script": l.script,
                    "parent_layer_id": l.parent_layer_id, "generated_by": l.generated_by,
                    "model_version": l.model_version, "confidence": l.confidence,
                    "location_id": l.source_location_id, "content": l.content} for l in layers],
        "layer_types_available": sorted({l.layer_type for l in session.scalars(
            select(TextLayer).where(TextLayer.source_location_id.in_(
                [loc.id for loc in session.scalars(select(SourceLocation).where(
                    SourceLocation.source_version_id == source_version_id)).all()]))).all()}),
        "segments": [{"id": s.id, "type": s.segment_type, "content": s.content,
                      "location_id": s.source_location_id, "layer_id": s.text_layer_id,
                      "metadata": s.metadata_json} for s in segments],
        "claims": [{"id": c.id, "subject": c.subject_ref, "predicate": c.predicate,
                    "epistemic_status": c.epistemic_status, "confidence": c.confidence,
                    "location_id": c.source_location_id, "layer_id": c.text_layer_id,
                    "object": c.object_json} for c in claims],
        "variants": [{"id": v.id, "group": v.variant_group_id, "text": v.variant_text,
                      "type": v.variant_type, "confidence": v.confidence,
                      "location_id": v.source_location_id} for v in variants],
        "dates": [{"id": d.id, "original": d.original_expression, "system": d.calendar_system,
                   "reign": d.reign_title, "reign_year": d.reign_year,
                   "normalized": [d.normalized_start, d.normalized_end],
                   "rule": d.conversion_rule_id, "confidence": d.confidence} for d in dates],
        "quantities": [{"id": q.id, "original_value": q.original_value_json, "original_unit": q.original_unit,
                        "type": q.quantity_type, "normalized": q.normalized_range_json,
                        "normalized_unit": q.normalized_unit, "rule": q.conversion_rule_id}
                       for q in quantities],
        "criticism": {"authenticity_status": criticism.authenticity_status if criticism else "NOT_ASSESSED",
                      "independence_status": criticism.independence_status if criticism else "UNKNOWN",
                      "known_biases": criticism.known_biases if criticism else [],
                      "transmission_notes": criticism.transmission_notes if criticism else None,
                      "survival_bias_notes": criticism.survival_bias_notes if criticism else None,
                      "confidence": criticism.confidence if criticism else 0.0},
        "genealogy": independence,
        "locations": [{"id": loc.id, "page": loc.page, "block_id": loc.block_id,
                       "char_start": loc.char_start, "char_end": loc.char_end,
                       "sheet": loc.sheet, "row": loc.row, "column": loc.column, "cell": loc.cell,
                       "locator": loc.locator_json} for loc in locations],
    }


@router.get("/locations/{location_id}")
def location_detail(location_id: str, session: Session = Depends(get_session)):
    location = session.get(SourceLocation, location_id)
    if location is None:
        raise HTTPException(404, detail={"code": "LOCATION_NOT_FOUND"})
    version = session.get(SourceVersion, location.source_version_id)
    structure = StructureService(session)
    return {"location": {"id": location.id, "source_version_id": location.source_version_id,
                         "page": location.page, "block_id": location.block_id,
                         "char_start": location.char_start, "char_end": location.char_end,
                         "sheet": location.sheet, "row": location.row, "column": location.column,
                         "cell": location.cell, "locator": location.locator_json,
                         "quote_hash": location.quote_hash},
            "version": {"id": version.id, "sha256": version.sha256, "filename": version.filename,
                        "immutable_path": version.immutable_path} if version else None,
            "text": _quoted_text(session, version, location),
            "layers": structure.layers_for_location(location_id),
            "claims": [{"id": c.id, "predicate": c.predicate, "epistemic_status": c.epistemic_status}
                       for c in session.scalars(select(Claim).where(
                           Claim.source_location_id == location_id)).all()]}


@router.get("/layers/{layer_id}/trace")
def trace_layer(layer_id: str, session: Session = Depends(get_session)):
    """Translation and normalization are derived layers; this walks back to the
    original they rest on (P0-3, adversarial item 38)."""
    chain = StructureService(session).trace_to_original(layer_id)
    if not chain:
        raise HTTPException(404, detail={"code": "LAYER_NOT_FOUND"})
    return {"chain": chain, "is_derived": chain[0]["layer_type"] not in
            {TextLayerType.TRANSCRIPTION.value, TextLayerType.ORIGINAL_IMAGE.value},
            "original_layer": chain[-1] if chain else None,
            "rule": "translation is a derived layer and never counts as original evidence"}


@router.post("/{source_version_id}/privacy")
def set_privacy(source_version_id: str, request: dict, session: Session = Depends(get_session)):
    privacy_class = (request or {}).get("privacy_class")
    if privacy_class not in {p.value for p in PrivacyClass}:
        raise HTTPException(422, detail={"code": "UNKNOWN_PRIVACY_CLASS", "value": privacy_class})
    try:
        return SourceVaultService(session).set_privacy_class(source_version_id, privacy_class,
                                                            str((request or {}).get("reason", "")))
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "SOURCE_VERSION_NOT_FOUND"}) from exc


@router.get("/{source_version_id}/fixity")
def fixity(source_version_id: str, session: Session = Depends(get_session)):
    try:
        return SourceVaultService(session).assert_untouched(source_version_id)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "SOURCE_VERSION_NOT_FOUND"}) from exc
    except Exception as exc:
        return {"status": "STORAGE_UNAVAILABLE", "reason": str(exc)[:200]}


def _page_image(version: SourceVersion, page: int | None) -> dict | None:
    """底稿层的"怎么取到像素"。

    以前这里直接回 `immutable_path`（本机绝对路径）：浏览器读不到它，
    而它又把机器目录结构泄漏给任何能打开页面的人。现在只回**同源相对 URL**，
    字节由 §5 的内容端点按 SourceVersion id 取。
    """
    suffix = Path(version.filename or "").suffix.lower()
    if suffix not in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".pdf"):
        return None
    kind = "pdf" if suffix == ".pdf" else "image"
    out = {"kind": kind,
           "content_url": f"/api/sources/versions/{version.id}/content",
           "sha256": version.sha256,
           "mime_type": version.mime_type or _guess_mime(version.filename),
           "privacy_class": version.privacy_class,
           "page": (page or 1) if kind == "pdf" else None,
           "bytes": None}
    if kind == "pdf":
        out["note"] = ("逐页光栅化由解析/OCR 适配器负责；本字段只给原始字节的同源出口，"
                       "不代表已经渲染出页面图像")
    return out


def _quoted_text(session: Session, version: SourceVersion | None, location: SourceLocation) -> str | None:
    """The quoted span, read from wherever the registry says a copy is reachable.

    Returns None (never a guess) when no copy is online -- an offline library means the
    text cannot be shown right now, not that the quotation is wrong.
    """
    from hcis.storage.vault_registry import BlobError, VaultRegistry

    if version is None:
        return None
    if location.char_start is None:
        return None
    try:
        path, _evidence = VaultRegistry(session).bytes_path(version)
    except BlobError:
        return None
    if not path.exists():
        return None
    from hcis.workers.pipeline import _read_text
    try:
        text = _read_text(path)
    except OSError:
        return None
    return text[location.char_start:(location.char_end or len(text))]


# --------------------------------------------------------------------------- #
# §5 原始字节出口（Level B 只读）：GAP-E16 / G-R1
#
# 为什么必须自己写而不用 StaticFiles：调用方只允许给 SourceVersion id，路径由服务器
# 从库里解析；任何 path=/filename=/file:// 形式的入参都不存在，所以"给一个静态目录"
# 反而是错的。相应地，边界检查、隐私分级、Range 语义都得在这里显式做，且必须可测。
# --------------------------------------------------------------------------- #
_LOOPBACK = {"127.0.0.1", "::1", "localhost", "testclient"}
_CHUNK = 1 << 20


def _vault_root_or_503() -> Path:
    from hcis.storage.runtime import StorageUnavailableError, get_runtime

    try:
        res = get_runtime().resolve()
    except StorageUnavailableError as exc:
        raise HTTPException(503, detail={"code": "STORAGE_UNAVAILABLE", **exc.detail}) from exc
    if not res.paths:
        raise HTTPException(503, detail={"code": "STORAGE_UNAVAILABLE",
                                         "reason": "史料库根未解析，取不了任何字节"})
    return Path(res.paths.source_vault)


def _inside_vault(candidate: Path, vault: Path) -> bool:
    """resolve() 之后再比：Windows 下 resolve() 会跟着 reparse point，
    所以"库内一个指向库外的链接"也会被判在界外。"""
    try:
        resolved = candidate.resolve()
        root = vault.resolve()
    except OSError:
        return False
    return resolved == root or root in resolved.parents


def _parse_range(header: str | None, size: int) -> tuple[int, int] | None:
    """返回 (start, end_inclusive)；None 表示无 Range；抛 ValueError 表示语法/边界非法。"""
    if not header:
        return None
    spec = header.strip()
    if "," in spec:
        raise ValueError("MULTIPLE_RANGES_UNSUPPORTED")
    unit, _, rest = spec.partition("=")
    if unit.strip().lower() != "bytes" or not rest:
        raise ValueError("RANGE_UNIT")
    start_s, _, end_s = rest.partition("-")
    if not start_s and not end_s:
        raise ValueError("RANGE_SYNTAX")
    if not start_s:                      # bytes=-N ⇒ 末尾 N 字节
        length = int(end_s)
        if length <= 0:
            raise ValueError("RANGE_SUFFIX_EMPTY")
        return max(0, size - length), max(0, size - 1)
    start = int(start_s)
    end = int(end_s) if end_s else size - 1
    if start < 0 or end < start or start >= max(size, 1):
        raise ValueError("RANGE_UNSATISFIABLE")
    return start, min(end, size - 1)


def _resolve_version_bytes(session, version) -> Path:
    """Where do this version's bytes live?  Registry first, legacy single-vault only
    for rows that predate the blob tables.

    Nothing here ever concludes a source was deleted from an unreachable disk: an
    offline library answers CONTENT_OFFLINE with the evidence still marked present.
    """
    from hcis.storage.vault_registry import BlobError, VaultRegistry

    try:
        registry = VaultRegistry(session)
        path, evidence = registry.bytes_path(version, require_readable=False)
    except BlobError as exc:
        if exc.code == "NO_BLOB_AND_NO_LEGACY_PATH":
            raise HTTPException(410, detail={"code": "VAULT_PATH_UNRECORDED",
                                             "reason": str(exc)}) from exc
        raise HTTPException(503, detail={"code": exc.code, "reason": str(exc),
                                         "source_present": (exc.resolution or {}).get("source_present"),
                                         "not_deleted_evidence": True}) from exc
    except Exception as exc:  # noqa: BLE001 - registry failure must not fake a 404
        raise HTTPException(503, detail={"code": "REGISTRY_UNAVAILABLE",
                                         "reason": f"{type(exc).__name__}: {exc}"}) from exc
    via = evidence.get("resolved_via")
    if via == "NONE":
        # the registry knows the bytes but no copy is reachable right now
        raise HTTPException(503, detail={"code": evidence.get("status") or "CONTENT_OFFLINE",
                                         "source_present": evidence.get("source_present"),
                                         "not_deleted_evidence": evidence.get("not_deleted_evidence"),
                                         "location_count": evidence.get("location_count"),
                                         "skipped_libraries": [
                                             {"library_id": s.get("library_id"),
                                              "reason": s.get("reason")}
                                             for s in evidence.get("skipped") or []],
                                         "reason": evidence.get("reason")})
    if via == "BLOB_LOCATION":
        resolved = path.resolve(strict=False)
        home = registry.contained_in_any_library(resolved)
        if not home["inside"]:
            # cannot happen through the resolver, but the boundary is asserted anyway
            raise HTTPException(403, detail={"code": "OUTSIDE_REGISTERED_LIBRARY",
                                             "reason": "解析出的字节不在任何已登记资料库内"})
        return resolved
    # LEGACY_IMMUTABLE_PATH: pre-L2 row.  Keep the original single-workspace-vault
    # boundary exactly -- the recorded column is compatibility metadata, and even as
    # metadata it may not take a request outside this workspace's vault.
    vault = _vault_root_or_503()
    declared = Path(str(evidence.get("legacy_path") or ""))
    if not _inside_vault(declared, vault):
        # 不回显解析后的绝对路径：那正是 §5 要消掉的泄漏
        raise HTTPException(403, detail={"code": "OUTSIDE_SOURCE_VAULT",
                                         "reason": "该版本登记的路径不在本工作区史料库边界内"})
    target = declared.resolve()
    if not target.is_file():
        raise HTTPException(410, detail={"code": "VAULT_FILE_MISSING",
                                         "reason": "原件当前不可读取（库里没有这个文件）"})
    return target


@router.get("/versions/{source_version_id}/content")
def version_content(source_version_id: str, request: Request,
                    session: Session = Depends(get_session)):
    """按 SourceVersion 取史料原始字节（只读，支持单段 Range）。

    安全契约：
    * 入参只有 source_version_id（库主键）；路径、文件名、file:// 一律不接受。
    * PHASE L2：字节位置由**资料库注册表**解析（blob → 任一在线 PhysicalLocation），
      所以原件在哪一块盘、库根搬到哪里，都不影响读取；解析出的路径必须落在某个
      已登记库之内，否则 403，且不回显任何本机路径。
    * 只有当这条记录根本没有 blob（L2 之前的旧行）时，才退回旧的"本工作区单一 vault 根"
      判定 —— 旧数据的行为不被这次改动打破。
    * 库全部不可达 ⇒ 503 CONTENT_OFFLINE 且 source_present=true；**绝不是 404/deleted**：
      摘掉一块盘不等于史料被删。
    * privacy_class=LOCAL_ONLY 时只服务回环地址；远程客户端拿不到字节（不绕过隐私分级）。
    """
    version = session.get(SourceVersion, source_version_id)
    if version is None:
        raise HTTPException(404, detail={"code": "SOURCE_VERSION_NOT_FOUND",
                                         "source_version_id": source_version_id})
    target = _resolve_version_bytes(session, version)
    privacy = (version.privacy_class or "LOCAL_PREFERRED").upper()
    client = getattr(request, "client", None)
    host = getattr(client, "host", None) if client else None
    if privacy == PrivacyClass.LOCAL_ONLY.value and host not in _LOOPBACK:
        raise HTTPException(403, detail={"code": "BLOCKED_PRIVACY_POLICY",
                                         "privacy_class": privacy,
                                         "reason": "LOCAL_ONLY 原件只允许本机读取"})

    size = target.stat().st_size
    etag = f'"{version.sha256}"'
    headers = {"ETag": etag, "Accept-Ranges": "bytes", "Cache-Control": "private, no-store",
               "X-HCIS-Privacy": privacy, "X-HCIS-Source-Version": version.id}
    inm = request.headers.get("if-none-match")
    if inm and inm.strip() == etag:
        return Response(status_code=304, headers=headers)
    try:
        mime = version.mime_type or _guess_mime(version.filename)
    except Exception:  # noqa: BLE001 —— 猜不出来就用八位流，不能让类型判断炸掉读取
        mime = "application/octet-stream"

    try:
        rng = _parse_range(request.headers.get("range"), size)
    except ValueError as exc:
        return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"},
                        content=str(exc))

    if rng is None:
        start, end, status = 0, max(size - 1, 0), 200
    else:
        start, end, status = rng[0], rng[1], 206

    def stream():
        with target.open("rb") as fh:
            fh.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                block = fh.read(min(_CHUNK, remaining))
                if not block:
                    break
                remaining -= len(block)
                yield block

    out = dict(headers)
    out["Content-Length"] = str(end - start + 1)
    if status == 206:
        out["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(stream(), status_code=status, headers=out, media_type=mime)


def _guess_mime(filename: str | None) -> str:
    import mimetypes

    guess, _ = mimetypes.guess_type(str(filename or ""))
    return guess or "application/octet-stream"
