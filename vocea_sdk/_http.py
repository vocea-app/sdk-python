"""La tubería única de peticiones: autenticación, descubrimiento, reintentos y
errores. Todos los métodos de `account`, `speech` y `calls` pasan por aquí."""

from __future__ import annotations

import os
import platform
import random
import time
from typing import Any, Callable, Mapping
from urllib.parse import urlsplit

import httpx

from ._discovery import (
    DiscoveryCache,
    DiscoveryDocument,
    DiscoveryProduct,
    base_allowed,
    is_local_url,
)
from ._retry import MAX_RETRY_AFTER_S, backoff_delay, is_safe_method, parse_retry_after
from ._version import __version__
from .errors import (
    VoceaAPIError,
    VoceaConfigError,
    VoceaConnectionError,
    VoceaProductUnavailableError,
    VoceaTimeoutError,
    build_api_error,
)

DEFAULT_ACCOUNT_URL = "https://account.vocea.app"
DEFAULT_TIMEOUT = 120.0
DEFAULT_MAX_RETRIES = 2
KEY_PREFIX = "vca_"


def mask_key(api_key: str) -> str:
    """`vca_` + 8 primeros hex + `…`: lo único de la clave que se muestra."""
    return api_key[: len(KEY_PREFIX) + 8] + "…"


def resolve_account_url(account_url: str | None) -> str:
    url = account_url or os.environ.get("VOCEA_ACCOUNT_URL") or DEFAULT_ACCOUNT_URL
    url = url.strip().rstrip("/")
    parts = urlsplit(url)
    if parts.scheme == "https" and parts.netloc:
        return url
    if parts.scheme == "http" and parts.netloc and is_local_url(url):
        return url
    raise VoceaConfigError(
        "account_url debe ser https:// (http:// solo para localhost, 127.0.0.1 o [::1])"
    )


def resolve_api_key(api_key: str | None) -> str:
    key = api_key if api_key else os.environ.get("VOCEA_API_KEY", "")
    key = key.strip()
    if not key:
        raise VoceaConfigError("falta la clave de API: pásala como api_key o define VOCEA_API_KEY")
    if not key.startswith(KEY_PREFIX):
        raise VoceaConfigError(
            "la credencial no es una clave de API de Vocea (debe empezar por vca_)"
        )
    return key


class Transport:
    """Cliente HTTP configurado: clave, descubrimiento, reintentos."""

    def __init__(
        self,
        *,
        api_key: str | None,
        account_url: str | None,
        timeout: float,
        max_retries: int,
        app_info: str | None,
        http_client: httpx.Client | None,
    ) -> None:
        self.api_key = resolve_api_key(api_key)
        self.account_url = resolve_account_url(account_url)
        if timeout <= 0:
            raise VoceaConfigError("timeout debe ser positivo")
        if max_retries < 0:
            raise VoceaConfigError("max_retries no puede ser negativo")
        self.timeout = float(timeout)
        self.max_retries = int(max_retries)
        self._owns_client = http_client is None
        self.client = http_client if http_client is not None else httpx.Client()
        ua = (
            f"vocea-sdk-python/{__version__} python/{platform.python_version()} "
            f"httpx/{httpx.__version__}"
        )
        self.user_agent = f"{ua} {app_info}" if app_info else ua
        # Sustituibles en las pruebas.
        self.clock: Callable[[], float] = time.monotonic
        self.wall: Callable[[], float] = time.time
        self.sleep: Callable[[float], None] = time.sleep
        self.rng = random.Random()
        self.discovery = DiscoveryCache(
            account_url=self.account_url,
            http=self.client,
            user_agent=self.user_agent,
            clock=lambda: self.clock(),
        )

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    # -- descubrimiento ------------------------------------------------

    def _base(self, product: str, *, force: bool) -> str:
        doc: DiscoveryDocument = self.discovery.get(force=force)
        local = self.discovery.local_mode
        base: str | None = None
        if product == "account":
            base = doc.account.api_base_url
        else:
            found: DiscoveryProduct | None = next(
                (p for p in doc.products if p.code == product), None
            )
            if found is not None:
                base = found.api_base_url
        if base is None or not base_allowed(base, local_mode=local):
            raise VoceaProductUnavailableError(product, self.account_url)
        return base

    # -- peticiones ----------------------------------------------------

    def request(
        self,
        product: str,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        json: Any = None,
        data: Mapping[str, Any] | None = None,
        files: Any = None,
        headers: Mapping[str, str] | None = None,
        idempotency_key: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
    ) -> Any:
        return self.request_full(
            product,
            method,
            path,
            query=query,
            json=json,
            data=data,
            files=files,
            headers=headers,
            idempotency_key=idempotency_key,
            timeout=timeout,
            max_retries=max_retries,
        )[0]

    def request_full(
        self,
        product: str,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        json: Any = None,
        data: Mapping[str, Any] | None = None,
        files: Any = None,
        headers: Mapping[str, str] | None = None,
        idempotency_key: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
    ) -> tuple[Any, httpx.Headers]:
        """Como `request`, pero devuelve también las cabeceras de la respuesta."""
        resp = self.send(
            product,
            method,
            path,
            query=query,
            json=json,
            data=data,
            files=files,
            headers=headers,
            idempotency_key=idempotency_key,
            timeout=timeout,
            max_retries=max_retries,
        )
        if resp.status_code == 204 or not resp.content:
            return None, resp.headers
        try:
            return resp.json(), resp.headers
        except ValueError as exc:
            raise VoceaAPIError(
                status=resp.status_code,
                code="invalid_response",
                message="la respuesta no es JSON válido",
                product=product,
                request_id=resp.headers.get("x-request-id"),
                body=resp.text[:2048],
            ) from exc

    def send(
        self,
        product: str,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        json: Any = None,
        data: Mapping[str, Any] | None = None,
        files: Any = None,
        headers: Mapping[str, str] | None = None,
        idempotency_key: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
        stream: bool = False,
        accept: str = "application/json",
    ) -> httpx.Response:
        """Envía con reintentos. Con `stream=True` el cuerpo queda sin leer y
        el llamador debe cerrar la respuesta."""
        retries = self.max_retries if max_retries is None else max_retries
        hdrs: dict[str, str] = {
            "Authorization": f"Bearer {self.api_key}",
            "User-Agent": self.user_agent,
            "Accept": accept,
        }
        if headers:
            hdrs.update(headers)
        if idempotency_key:
            hdrs["Idempotency-Key"] = idempotency_key
        has_key = any(k.lower() == "idempotency-key" for k in hdrs)
        safe = is_safe_method(method, has_key)
        params = ({k: v for k, v in query.items() if v is not None} if query else None) or None
        tmo = httpx.Timeout(self.timeout if timeout is None else timeout)

        attempt = 0
        force = False
        refreshed = False
        while True:
            base = self._base(product, force=force)
            force = False
            try:
                request = self.client.build_request(
                    method.upper(),
                    base + path,
                    headers=hdrs,
                    params=params,
                    json=json,
                    data=data,
                    files=files,
                    timeout=tmo,
                )
                resp = self.client.send(request, stream=stream)
            except httpx.ConnectError as exc:
                # Falló antes de enviar: seguro para cualquier método. Si el
                # host se movió, el descubrimiento fresco lo dirá.
                if attempt < retries:
                    if not refreshed:
                        force = refreshed = True
                    self.sleep(backoff_delay(attempt, self.rng))
                    attempt += 1
                    continue
                raise VoceaConnectionError(f"no se pudo conectar: {exc}") from exc
            except httpx.TimeoutException as exc:
                if safe and attempt < retries:
                    self.sleep(backoff_delay(attempt, self.rng))
                    attempt += 1
                    continue
                raise VoceaTimeoutError(f"tiempo de espera agotado: {exc}") from exc
            except httpx.TransportError as exc:
                if safe and attempt < retries:
                    self.sleep(backoff_delay(attempt, self.rng))
                    attempt += 1
                    continue
                raise VoceaConnectionError(f"error de red: {exc}") from exc

            if resp.is_success:
                return resp

            resp.read()
            resp.close()
            retry_after = parse_retry_after(resp.headers.get("retry-after"), self.wall())
            error = build_api_error(
                status=resp.status_code,
                content=resp.content,
                product=product,
                request_id=resp.headers.get("x-request-id"),
                retry_after=retry_after,
            )
            delay = self._retry_delay(
                error, resp.status_code, retry_after, safe, has_key, attempt, retries
            )
            if delay is None:
                raise error
            self.sleep(delay)
            attempt += 1

    def _retry_delay(
        self,
        error: VoceaAPIError,
        status: int,
        retry_after: float | None,
        safe: bool,
        has_key: bool,
        attempt: int,
        retries: int,
    ) -> float | None:
        if attempt >= retries:
            return None
        if status == 429:
            if retry_after is None:
                return None
        elif status in (502, 503, 504):
            if not safe or error.code == "settlement_pending":
                return None
        elif status == 409:
            if not (has_key and error.code == "idempotency_in_progress"):
                return None
        else:
            return None
        if retry_after is not None:
            return None if retry_after > MAX_RETRY_AFTER_S else retry_after
        return backoff_delay(attempt, self.rng)
