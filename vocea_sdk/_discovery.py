"""Descubrimiento de hosts: `GET {account_url}/.well-known/vocea.json` (§1.4)."""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from typing import Any, Callable, Mapping
from urllib.parse import urlsplit

import httpx

from ._models import Model
from .errors import VoceaDiscoveryError

DISCOVERY_PATH = "/.well-known/vocea.json"
DISCOVERY_TIMEOUT_S = 10.0
MIN_TTL_S = 30.0
MAX_TTL_S = 3600.0
DEFAULT_TTL_S = 300.0
STALE_LIMIT_S = 24 * 3600.0
RETRY_AFTER_FAILURE_S = 30.0
LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})

_MAX_AGE = re.compile(r"max-age\s*=\s*(\d+)", re.IGNORECASE)


@dataclass
class DiscoveryAccount(Model):
    api_base_url: str
    app_url: str | None


@dataclass
class DiscoveryProduct(Model):
    code: str
    name: str | None
    api_base_url: str
    app_url: str | None


@dataclass
class DiscoveryDocument(Model):
    version: int
    account: DiscoveryAccount
    products: list[DiscoveryProduct]

    _nested = {
        "account": (DiscoveryAccount, False),
        "products": (DiscoveryProduct, True),
    }


def is_local_url(url: str) -> bool:
    return (urlsplit(url).hostname or "") in LOCAL_HOSTS


def base_allowed(base: str, *, local_mode: bool) -> bool:
    """`https://` siempre; `http://` solo a localhost si el origen es local."""
    parts = urlsplit(base)
    if parts.scheme == "https":
        return True
    return parts.scheme == "http" and local_mode and is_local_url(base)


def parse_document(data: Any) -> DiscoveryDocument:
    if not isinstance(data, Mapping):
        raise VoceaDiscoveryError("el documento de descubrimiento no es un objeto JSON")
    version = data.get("version")
    if version != 1 or isinstance(version, bool):
        raise VoceaDiscoveryError(
            f"versión del descubrimiento no soportada: {version!r}; actualiza el SDK"
        )
    account = data.get("account")
    base = account.get("api_base_url") if isinstance(account, Mapping) else None
    if not isinstance(base, str) or not _is_absolute(base):
        raise VoceaDiscoveryError(
            "el descubrimiento no trae account.api_base_url como URL absoluta"
        )
    products_raw = data.get("products")
    if not isinstance(products_raw, list):
        raise VoceaDiscoveryError("el descubrimiento no trae `products` como lista")
    products: list[DiscoveryProduct] = []
    for item in products_raw:
        if not isinstance(item, Mapping):
            continue
        code, pbase = item.get("code"), item.get("api_base_url")
        if not (isinstance(code, str) and code and isinstance(pbase, str) and pbase):
            continue
        product = DiscoveryProduct.from_dict(item)
        product.api_base_url = pbase.rstrip("/")
        products.append(product)
    assert isinstance(account, Mapping)
    acc = DiscoveryAccount.from_dict(account)
    acc.api_base_url = base.rstrip("/")
    doc = DiscoveryDocument(version=1, account=acc, products=products)
    doc.raw = dict(data)
    return doc


def _is_absolute(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def _ttl(headers: httpx.Headers) -> float:
    match = _MAX_AGE.search(headers.get("cache-control", ""))
    if not match:
        return DEFAULT_TTL_S
    return min(MAX_TTL_S, max(MIN_TTL_S, float(match.group(1))))


@dataclass
class _Entry:
    doc: DiscoveryDocument
    etag: str | None
    expires_at: float


class _Flight:
    def __init__(self) -> None:
        self.event = threading.Event()
        self.doc: DiscoveryDocument | None = None
        self.error: BaseException | None = None


class DiscoveryCache:
    """Caché en memoria del documento, con una sola petición en vuelo."""

    def __init__(
        self,
        *,
        account_url: str,
        http: httpx.Client,
        user_agent: str,
        clock: Callable[[], float],
    ) -> None:
        self.account_url = account_url
        self.url = account_url + DISCOVERY_PATH
        self._http = http
        self._user_agent = user_agent
        self._clock = clock
        self._lock = threading.Lock()
        self._entry: _Entry | None = None
        self._flight: _Flight | None = None
        self._retry_not_before = 0.0

    @property
    def local_mode(self) -> bool:
        return urlsplit(self.account_url).scheme == "http" and is_local_url(self.account_url)

    def get(self, *, force: bool = False, strict: bool = False) -> DiscoveryDocument:
        """El documento vigente.

        `force` salta la caché; `strict` hace que un fallo se propague en vez
        de usar la copia caducada (lo usa `refresh_discovery()`).
        """
        with self._lock:
            entry = self._entry
            now = self._clock()
            if not force and entry is not None:
                if now < entry.expires_at:
                    return entry.doc
                if now < self._retry_not_before and now - entry.expires_at < STALE_LIMIT_S:
                    return entry.doc
            flight = self._flight
            leader = flight is None
            if flight is None:
                flight = self._flight = _Flight()
        if leader:
            try:
                flight.doc = self._revalidate(strict)
            except BaseException as exc:  # lo reciben también los que esperan
                flight.error = exc
            finally:
                with self._lock:
                    self._flight = None
                flight.event.set()
        else:
            flight.event.wait()
        if flight.error is not None:
            raise flight.error
        assert flight.doc is not None
        return flight.doc

    # ------------------------------------------------------------------

    def _revalidate(self, strict: bool) -> DiscoveryDocument:
        entry = self._entry
        try:
            return self._fetch(entry)
        except VoceaDiscoveryError:
            now = self._clock()
            if not strict and entry is not None and now - entry.expires_at < STALE_LIMIT_S:
                with self._lock:
                    self._retry_not_before = now + RETRY_AFTER_FAILURE_S
                return entry.doc
            raise

    def _fetch(self, entry: _Entry | None) -> DiscoveryDocument:
        headers = {"Accept": "application/json", "User-Agent": self._user_agent}
        if entry is not None and entry.etag:
            headers["If-None-Match"] = entry.etag
        try:
            resp = self._http.get(
                self.url,
                headers=headers,
                timeout=DISCOVERY_TIMEOUT_S,
                follow_redirects=False,
            )
        except httpx.HTTPError as exc:
            raise self._error(str(exc) or type(exc).__name__) from exc
        now = self._clock()
        if resp.status_code == 304 and entry is not None:
            new = _Entry(entry.doc, entry.etag, now + _ttl(resp.headers))
        elif resp.status_code == 200:
            try:
                data = resp.json()
            except ValueError as exc:
                raise self._error("el cuerpo no es JSON") from exc
            try:
                doc = parse_document(data)
            except VoceaDiscoveryError as exc:
                raise self._error(str(exc)) from exc
            new = _Entry(doc, resp.headers.get("etag"), now + _ttl(resp.headers))
        else:
            raise self._error(f"respuesta HTTP {resp.status_code}")
        with self._lock:
            self._entry = new
            self._retry_not_before = 0.0
        return new.doc

    def _error(self, cause: str) -> VoceaDiscoveryError:
        return VoceaDiscoveryError(
            f"no se pudo leer el descubrimiento de {self.account_url}: {cause}"
        )
