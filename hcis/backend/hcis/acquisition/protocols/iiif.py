"""IIIF Presentation / Image protocol mixin (docs/24 §3 priority 2).

IIIF is the reason a digitised Ming blockbook and a photograph of a Ming bronze
can be handled by the same code path: the manifest already declares the canvas
order, the image service, the repository and — critically for us — the licence
URL. Gallica, the BnF, LoC and Europeana all expose IIIF.

The mixin deliberately distinguishes:

* the *manifest* address (what HCIS cites),
* the *image service* base (what HCIS may request tiles from, if the returned
  rights permit it),
* the *rendering* URL for a whole page, built from the Image API template rather
  than guessed, so a download can be reproduced exactly.
"""
from __future__ import annotations

import re
from typing import Any

from hcis.core.enums_ext import ConnectorProtocol

IIIF_CONTEXTS = ("http://iiif.io/api/presentation/2/context.json",
                 "http://iiif.io/api/presentation/3/context.json",
                 "http://iiif.io/api/image/2/context.json",
                 "http://iiif.io/api/image/3/context.json")

_IMAGE_TEMPLATE_RE = re.compile(r"\{?\s*(region|size|rotation|quality)\s*\}?")


class IiifMixin:
    """Parse IIIF manifests and build reproducible image requests."""

    PROTOCOL = ConnectorProtocol.IIIF
    IIIF_RETRIEVAL_METHOD = "IIIF_PRESENTATION_API"

    # ------------------------------------------------------------------ #
    @staticmethod
    def _label(value: Any) -> str | None:
        """IIIF v2 labels are strings; v3 labels are ``{lang: [text]}``."""
        if isinstance(value, str):
            return value.strip() or None
        if isinstance(value, dict):
            for key in ("zh", "fr", "en", "de", "none", "@value"):
                found = value.get(key)
                if isinstance(found, list) and found:
                    return str(found[0]).strip() or None
                if isinstance(found, str):
                    return found.strip() or None
            for found in value.values():
                if isinstance(found, list) and found:
                    return str(found[0]).strip() or None
        if isinstance(value, list):
            return IiifMixin._label(value[0]) if value else None
        return None

    @staticmethod
    def manifest_metadata(manifest: dict) -> dict[str, Any]:
        """Flatten a manifest's ``metadata`` pairs into a dict."""
        out: dict[str, Any] = {}
        for pair in manifest.get("metadata") or []:
            key = IiifMixin._label(pair.get("label"))
            value = IiifMixin._label(pair.get("value"))
            if not key:
                continue
            if key in out:
                existing = out[key]
                out[key] = (existing if isinstance(existing, list) else [existing]) + [value]
            else:
                out[key] = value
        return out

    @classmethod
    def canvases(cls, manifest: dict) -> list[dict]:
        """Ordered canvas list with the image service and rendering of each page."""
        canvases: list[dict] = []
        sequences = manifest.get("sequences") or manifest.get("items") or []
        for sequence in sequences:
            for canvas in (sequence.get("canvases") if isinstance(sequence, dict)
                           else sequence.get("items") or []):
                images = canvas.get("images") or []
                body = images[0].get("resource", images[0]) if images else {}
                service = (body.get("service") or canvas.get("service") or [])
                if isinstance(service, dict):
                    service = [service]
                service_base = None
                for entry in service:
                    if not isinstance(entry, dict):
                        continue
                    entry_id = entry.get("@id") or entry.get("id") or ""
                    if "/image/" in entry_id or entry.get("profile", "").startswith("http://iiif.io/api/image"):
                        service_base = entry_id
                        break
                resource_id = body.get("@id") or body.get("id")
                if isinstance(resource_id, list):
                    resource_id = resource_id[0] if resource_id else None
                canvases.append({
                    "canvas_id": canvas.get("@id") or canvas.get("id"),
                    "label": cls._label(canvas.get("label")),
                    "width": canvas.get("width"),
                    "height": canvas.get("height"),
                    "image_service": service_base,
                    "image_resource": resource_id,
                    "format": body.get("format"),
                })
        return canvases

    @classmethod
    def first_media_url(cls, manifest: dict) -> str | None:
        for canvas in cls.canvases(manifest):
            if canvas.get("image_resource"):
                return str(canvas["image_resource"])
        thumbnail = manifest.get("thumbnail")
        if isinstance(thumbnail, dict):
            return thumbnail.get("@id") or thumbnail.get("id")
        if isinstance(thumbnail, str):
            return thumbnail
        auto = manifest.get("seeAlso")
        return None if not auto else None

    @staticmethod
    def image_render(service_base: str, *, region: str = "full", size: str = "max",
                     rotation: str = "0", quality: str = "default",
                     fmt: str = "jpg") -> str:
        """Build an Image API 2.x request URL.

        Deterministic construction is the point: provenance has to state the
        exact bytes-forming URL, not 'some tile'.
        """
        base = service_base.rstrip("/")
        if base.endswith("/info.json"):
            base = base[: -len("/info.json")]
        return f"{base}/{region}/{size}/{rotation}/{quality}.{fmt}"

    @staticmethod
    def rights_from_manifest(manifest: dict) -> list[str]:
        """Every licence/rights string the manifest itself states.

        A Gallica-style general *conditions* URL is kept verbatim — it is not an
        affirmative licence and ``rights.classify_signal`` will treat it that way.
        """
        found: list[str] = []
        for key in ("license", "rights", "attribution", "logo"):
            value = manifest.get(key)
            if isinstance(value, str) and value:
                found.append(value)
            elif isinstance(value, list):
                found.extend(str(v) for v in value if v)
            elif isinstance(value, dict):
                label = IiifMixin._label(value)
                if label:
                    found.append(label)
        for pair in manifest.get("metadata") or []:
            key = (IiifMixin._label(pair.get("label")) or "").lower()
            if any(word in key for word in ("rights", "license", "licence", "usage",
                                            "conditions", "domaine")):
                value = IiifMixin._label(pair.get("value"))
                if value:
                    found.append(f"{key}: {value}")
        return found

    # ------------------------------------------------------------------ #
    async def get_manifest(self, manifest_url: str) -> dict:
        payload = await self.get_json(manifest_url, kind="iiif_manifest",
                                      headers={"Accept": "application/json"})
        if not isinstance(payload, dict):
            raise ValueError(f"IIIF_MANIFEST_NOT_AN_OBJECT:{manifest_url}")
        return payload

    async def manifest_candidate(self, manifest: dict, *, endpoint: str | None = None,
                                 external_id: str | None = None,
                                 relevance: float | None = None) -> dict:
        from hcis.acquisition.protocols.rest_json import normalize_candidate

        metadata = self.manifest_metadata(manifest)
        media = self.first_media_url(manifest)
        raw = {
            "title": self._label(manifest.get("label") or manifest.get("title")),
            "description": self._label(manifest.get("description") or manifest.get("summary")),
            "rights": self.rights_from_manifest(manifest),
            "license": manifest.get("license"),
            "landing_url": manifest.get("@id") or manifest.get("id"),
            "media_url": media,
            "metadata_url": manifest.get("@id") or manifest.get("id"),
            "persistent_identifier": _ark_of(manifest.get("@id") or manifest.get("id") or ""),
            "creator": metadata.get("Author") or metadata.get("Creator") or metadata.get("Auteur"),
            "date": metadata.get("Date") or metadata.get("date") or metadata.get("Publication date"),
            "language": _flatten_language(metadata.get("Language")),
            "subjects": _split_subjects(metadata.get("Subject") or metadata.get("Sujet")),
            "format": "application/json",
            "institutional_collection": metadata.get("Repository") or manifest.get("attribution"),
            "manifest_url": manifest.get("@id") or manifest.get("id"),
            "canvas_count": len(self.canvases(manifest)),
            "canvases": self.canvases(manifest)[:20],
        }
        return normalize_candidate(
            raw, provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            collection=raw["institutional_collection"],
            retrieval_method=self.IIIF_RETRIEVAL_METHOD,
            protocol=ConnectorProtocol.IIIF, endpoint=endpoint or raw["metadata_url"],
            external_id=external_id or raw["persistent_identifier"], relevance=relevance,
            connector_version=self.CONNECTOR_VERSION)


def _ark_of(url: str) -> str | None:
    match = re.search(r"ark:\s*/?([0-9]{5}/[A-Za-z0-9\-]+)", url or "", re.IGNORECASE)
    return match.group(0).replace(" ", "") if match else None


def _flatten_language(value: Any) -> str | None:
    if isinstance(value, list):
        return ", ".join(str(v) for v in value if v) or None
    return str(value) if value else None


def _split_subjects(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        items: list[str] = []
        for entry in value:
            items.extend(_split_subjects(entry))
        return items
    return [s.strip() for s in re.split(r"[;｜|]", str(value)) if s.strip()]
