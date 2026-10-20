"""Secret storage for the Model Control Center.

``docs/20`` §2 and gate ``M0``/``M12`` are unambiguous: an API key must never be
written into an ordinary database column or a plain config file — the database
only ever holds a ``secret_ref``. This module owns the *content* side.

Backends, in preference order:

1. :class:`KeyringSecretStore` — the OS credential vault (Windows Credential
   Manager / macOS Keychain / freedesktop Secret Service) through ``keyring``.
   This is what the spec calls "优先：OS keychain / credential vault".
2. :class:`FernetFileSecretStore` — encrypted-at-rest local fallback
   (``cryptography`` Fernet, key file inside the app config dir, never the
   workspace DB, never plaintext).
3. :class:`InMemorySecretStore` — tests only.

Every ref is scheme-addressed so a ref keeps resolving after a machine moves:
``keychain://hcis/provider/<id>`` vs ``secretfile://hcis/provider/<id>``.

This module deliberately satisfies the LOCKED ``hcis.model_control.contracts.SecretStore``
protocol (``put``/``get``/``delete``) without importing it into anything else,
so no provider or route can guess its way around the store.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

KEYRING_SERVICE = "hcis.model_control"
KEYCHAIN_SCHEME = "keychain://"
FILE_SCHEME = "secretfile://"
MEMORY_SCHEME = "memory://"
_INVALID_REF = re.compile(r"^[\w./:+-]*$")


class SecretStoreError(RuntimeError):
    """Raised when a secret cannot be read/written, with a machine code."""

    def __init__(self, code: str, detail: dict | None = None):
        super().__init__(code if not detail else f"{code}:{json.dumps(detail, ensure_ascii=False)}")
        self.code = code
        self.detail = detail or {}


def ref_for(provider_id: str, scheme: str) -> str:
    """Builds the ref that goes into ``ProviderProfile.secret_ref``."""
    return f"{scheme}{KEYRING_SERVICE.split('.')[0]}/provider/{provider_id}"


def scheme_of(secret_ref: str) -> str:
    for scheme in (KEYCHAIN_SCHEME, FILE_SCHEME, MEMORY_SCHEME):
        if str(secret_ref or "").startswith(scheme):
            return scheme
    return ""


def is_secret_ref(value: str) -> bool:
    value = str(value or "")
    return bool(scheme_of(value)) and bool(_INVALID_REF.match(value))


def looks_like_plaintext_api_key(value: str) -> bool:
    """Heuristic guard used by the registry and the tests to refuse writing an
    actual key into a DB column instead of a ref."""
    value = str(value or "")
    if not value or is_secret_ref(value):
        return False
    if len(value) < 12 or value.startswith(("http://", "https://", "/", ".")):
        return False
    return bool(re.match(r"^(sk|ak|pk|api|xai|AIza|sk-ant|key)[-_.][\w-]{6,}$", value)) or (
        len(value) >= 24 and re.match(r"^[\w\-\.=+/]+$", value) is not None
        and " " not in value and "://" not in value)


# --------------------------------------------------------------------------- #
# backends
# --------------------------------------------------------------------------- #
class InMemorySecretStore:
    """Ephemeral store for unit tests. ``put`` returns a memory:// ref."""

    def __init__(self):
        self._items: dict[str, str] = {}
        self._lock = threading.RLock()

    def put(self, key: str, secret: str) -> str:
        ref = key if is_secret_ref(key) else f"{MEMORY_SCHEME}{key}"
        with self._lock:
            self._items[ref] = secret
        return ref

    def get(self, secret_ref: str) -> str:
        with self._lock:
            if secret_ref not in self._items:
                raise SecretStoreError("SECRET_NOT_FOUND", {"ref_scheme": scheme_of(secret_ref) or "INVALID"})
            return self._items[secret_ref]

    def delete(self, secret_ref: str) -> None:
        with self._lock:
            self._items.pop(secret_ref, None)

    def list_refs(self) -> list[str]:
        return sorted(self._items)

    def is_configured(self, secret_ref: str | None) -> bool:
        return bool(secret_ref) and secret_ref in self._items


class KeyringSecretStore:
    """OS credential vault. Available and verified on this machine
    (``keyring.backends.Windows.WinVaultKeyring``)."""

    scheme = KEYCHAIN_SCHEME

    def __init__(self, service: str = KEYRING_SERVICE):
        self.service = service
        import keyring  # local import: optional backend, never a domain dependency
        self._api = keyring

    def available(self) -> tuple[bool, str]:
        try:
            backend = self._api.get_keyring()
        except Exception as exc:  # pragma: no cover - backend discovery failure
            return False, f"KEYRING_BACKEND_ERROR:{type(exc).__name__}"
        name = type(backend).__name__
        if name in ("fail", "NullKeyring") or "fail" in str(backend).lower():
            return False, "KEYRING_BACKEND_UNAVAILABLE"
        return True, name

    def put(self, key: str, secret: str) -> str:
        ref = key if is_secret_ref(key) else f"{self.scheme}{key}"
        username = ref[len(self.scheme):] if ref.startswith(self.scheme) else ref
        try:
            self._api.set_password(self.service, username, secret)
        except Exception as exc:
            raise SecretStoreError("SECRET_WRITE_FAILED", {"backend": "keyring",
                                                           "reason": type(exc).__name__}) from exc
        return ref

    def get(self, secret_ref: str) -> str:
        if not secret_ref.startswith(self.scheme):
            raise SecretStoreError("SECRET_REF_SCHEME_MISMATCH",
                                   {"expected": self.scheme, "got": scheme_of(secret_ref) or "INVALID"})
        try:
            value = self._api.get_password(self.service, secret_ref[len(self.scheme):])
        except Exception as exc:
            raise SecretStoreError("SECRET_READ_FAILED", {"reason": type(exc).__name__}) from exc
        if value is None:
            raise SecretStoreError("SECRET_NOT_FOUND", {"ref": secret_ref})
        return value

    def delete(self, secret_ref: str) -> None:
        if not secret_ref.startswith(self.scheme):
            return
        try:
            self._api.delete_password(self.service, secret_ref[len(self.scheme):])
        except Exception:
            # Deleting an absent credential is not an error for the caller.
            pass

    def list_refs(self) -> list[str]:
        """Keyring has no portable enumeration; refs are discovered from the DB."""
        return []


class FernetFileSecretStore:
    """Encrypted-at-rest fallback inside the app config dir.

    Not a substitute for the OS vault, but it guarantees the two properties the
    gates actually check: no plaintext in the DB, no plaintext on disk.
    """

    scheme = FILE_SCHEME

    def __init__(self, directory: Path | str | None = None):
        if directory is None:
            from hcis.storage import app_config
            directory = app_config.config_dir() / "secrets"
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self._path = self.directory / "model_control.secrets.json"

    # -- key material ------------------------------------------------------- #
    def _key_file(self) -> Path:
        return self.directory / "model_control.key"

    def _master_key(self) -> bytes:
        kf = self._key_file()
        env = os.environ.get("HCIS_SECRET_MASTER_KEY")
        if env:
            return base64.urlsafe_b64decode(env.encode("utf-8"))
        if not kf.exists():
            from cryptography.fernet import Fernet
            kf.write_bytes(Fernet.generate_key())
            try:
                os.chmod(kf, 0o600)
            except OSError:  # pragma: no cover - Windows ignores quietly
                pass
        return kf.read_bytes()

    def _fernet(self):
        from cryptography.fernet import Fernet
        return Fernet(self._master_key())

    def _read(self) -> dict:
        if not self._path.exists():
            return {}
        try:
            blob = json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise SecretStoreError("SECRET_STORE_CORRUPT", {"reason": str(exc)}) from exc
        return blob.get("items", {})

    def _write(self, items: dict) -> None:
        from hcis.storage.workspace import atomic_write_json
        atomic_write_json(self._path, {"schema": 1, "encrypted": True, "items": items})

    # -- protocol ---------------------------------------------------------- #
    def put(self, key: str, secret: str) -> str:
        ref = key if is_secret_ref(key) else f"{self.scheme}{key}"
        items = self._read()
        items[ref] = base64.b64encode(self._fernet().encrypt(secret.encode("utf-8"))).decode("ascii")
        self._write(items)
        return ref

    def get(self, secret_ref: str) -> str:
        if not secret_ref.startswith(self.scheme):
            raise SecretStoreError("SECRET_REF_SCHEME_MISMATCH",
                                   {"expected": self.scheme, "got": scheme_of(secret_ref) or "INVALID"})
        blob = self._read().get(secret_ref)
        if blob is None:
            raise SecretStoreError("SECRET_NOT_FOUND", {"ref": secret_ref})
        from cryptography.fernet import Fernet, InvalidToken
        try:
            return Fernet(self._master_key()).decrypt(base64.b64decode(blob.encode("ascii"))).decode("utf-8")
        except InvalidToken as exc:
            raise SecretStoreError("SECRET_DECRYPT_FAILED", {"ref": secret_ref}) from exc

    def delete(self, secret_ref: str) -> None:
        items = self._read()
        if items.pop(secret_ref, None) is not None:
            self._write(items)

    def list_refs(self) -> list[str]:
        return sorted(self._read())

    def is_configured(self, secret_ref: str | None) -> bool:
        return bool(secret_ref) and secret_ref in self._read()


class CompositeSecretStore:
    """Routes by ref scheme; ``put`` prefers the strongest available backend."""

    def __init__(self, stores: list[object], default_scheme: str | None = None):
        self.stores = list(stores)
        self._by_scheme = {}
        for store in self.stores:
            scheme = getattr(store, "scheme", None) or (MEMORY_SCHEME if isinstance(store, InMemorySecretStore) else "")
            if scheme:
                self._by_scheme[scheme] = store
        self.default_scheme = default_scheme or self._preferred_scheme()

    def _preferred_scheme(self) -> str:
        for store in self.stores:
            if isinstance(store, KeyringSecretStore):
                ok, _ = store.available()
                if ok:
                    return KEYCHAIN_SCHEME
        for store in self.stores:
            if isinstance(store, FernetFileSecretStore):
                return FILE_SCHEME
        return MEMORY_SCHEME

    def backend_info(self) -> dict:
        info: dict[str, dict] = {}
        for store in self.stores:
            name = type(store).__name__
            if isinstance(store, KeyringSecretStore):
                ok, detail = store.available()
                info[name] = {"available": ok, "detail": detail}
            else:
                info[name] = {"available": True, "detail": getattr(store, "scheme", "")}
        return {"default": self.default_scheme, "backends": info}

    def store_for(self, secret_ref: str):
        store = self._by_scheme.get(scheme_of(secret_ref))
        if store is None:
            raise SecretStoreError("SECRET_REF_SCHEME_UNKNOWN",
                                   {"ref_scheme": scheme_of(secret_ref) or "INVALID"})
        return store

    def put(self, key: str, secret: str) -> str:
        ref = key if is_secret_ref(key) else f"{self.default_scheme}{key}"
        return self.store_for(ref).put(ref, secret)

    def get(self, secret_ref: str) -> str:
        return self.store_for(secret_ref).get(secret_ref)

    def delete(self, secret_ref: str) -> None:
        try:
            store = self.store_for(secret_ref)
        except SecretStoreError:
            return
        store.delete(secret_ref)

    def is_configured(self, secret_ref: str | None) -> bool:
        if not secret_ref:
            return False
        try:
            self.get(secret_ref)
        except SecretStoreError:
            return False
        return True


# --------------------------------------------------------------------------- #
# process-level accessor
# --------------------------------------------------------------------------- #
_store: SecretStore | None = None


def build_default_store() -> CompositeSecretStore:
    stores: list[object] = [InMemorySecretStore()]
    try:
        keyring_store = KeyringSecretStore()
        if keyring_store.available()[0]:
            stores.insert(0, keyring_store)
    except Exception:  # pragma: no cover - keyring import/backend failure
        pass
    stores.append(FernetFileSecretStore())
    return CompositeSecretStore(stores)


def get_secret_store(reload: bool = False):
    global _store
    if _store is None or reload:
        _store = build_default_store()
    return _store


def set_secret_store(store) -> None:
    """Dependency injection seam for tests and for advanced deployments."""
    global _store
    _store = store


def reset_secret_store() -> None:
    global _store
    _store = None


@dataclass
class SecretStatus:
    """What the Settings UI shows instead of the key itself."""
    provider_id: str
    configured: bool
    secret_ref: str | None = None
    backend: str | None = None
    detail: str | None = None

    def as_dict(self) -> dict:
        return {"provider_id": self.provider_id, "configured": self.configured,
                "secret_ref": self.secret_ref, "backend": self.backend, "detail": self.detail}
