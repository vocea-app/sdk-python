from __future__ import annotations

from types import TracebackType
from typing import Any, Mapping

import httpx

from ._discovery import DiscoveryDocument, DiscoveryProduct
from ._http import (
    DEFAULT_MAX_RETRIES,
    DEFAULT_TIMEOUT,
    Transport,
    mask_key,
)
from .account import Account
from .calls import Calls
from .speech import Speech


class VoceaClient:
    """Cliente de Vocea: `account`, `speech` y `calls` sobre un solo host.

        with VoceaClient() as vocea:           # VOCEA_API_KEY en el entorno
            print(vocea.account.wallet.get().available_usd)

    Construirlo no hace red: el documento de descubrimiento
    (`{account_url}/.well-known/vocea.json`) se pide en la primera llamada.

    Args:
        api_key: clave de organización `vca_…`. Sin ella, `VOCEA_API_KEY`.
        account_url: por omisión `VOCEA_ACCOUNT_URL` o `https://account.vocea.app`.
        timeout: segundos por petición (por fase: conexión, envío y lectura).
        max_retries: reintentos (0 los desactiva); hasta `1 + max_retries` intentos.
        app_info: texto que se añade al `User-Agent`.
        http_client: `httpx.Client` propio (pruebas, proxies); no se cierra con
            `close()`.
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        account_url: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        app_info: str | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._transport = Transport(
            api_key=api_key,
            account_url=account_url,
            timeout=timeout,
            max_retries=max_retries,
            app_info=app_info,
            http_client=http_client,
        )
        self.account = Account(self._transport)
        self.speech = Speech(self._transport)
        self.calls = Calls(self._transport)

    # -- ciclo de vida ---------------------------------------------------

    def close(self) -> None:
        self._transport.close()

    def __enter__(self) -> VoceaClient:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def __repr__(self) -> str:
        t = self._transport
        return f"VoceaClient(api_key={mask_key(t.api_key)!r}, account_url={t.account_url!r})"

    # -- descubrimiento --------------------------------------------------

    def discovery(self) -> DiscoveryDocument:
        """El documento de descubrimiento vigente (de la caché o pidiéndolo)."""
        return self._transport.discovery.get()

    def refresh_discovery(self) -> None:
        """Lo pide ya, saltando la caché. Si falla, lanza `VoceaDiscoveryError`."""
        self._transport.discovery.get(force=True, strict=True)

    def products(self) -> list[DiscoveryProduct]:
        """Los productos publicados en el descubrimiento."""
        return list(self.discovery().products)

    # -- puerta genérica -------------------------------------------------

    def request(
        self,
        product: str,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        json: Any = None,
        files: Any = None,
        data: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        idempotency_key: str | None = None,
        timeout: float | None = None,
    ) -> Any:
        """Llama a cualquier ruta de cualquier producto que publique el
        descubrimiento, con autenticación, reintentos y errores del SDK.

        `product` es un `code` del descubrimiento (`"account"` apunta a la API
        de la cuenta); `path` es relativo a su base y empieza por `/`. Devuelve
        el JSON decodificado (`None` en un `204`).
        """
        return self._transport.request(
            product,
            method,
            path,
            query=query,
            json=json,
            files=files,
            data=data,
            headers=headers,
            idempotency_key=idempotency_key,
            timeout=timeout,
        )
