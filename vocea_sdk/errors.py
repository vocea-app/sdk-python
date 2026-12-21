"""Errores del SDK.

    VoceaError
    ├── VoceaConfigError
    ├── VoceaDiscoveryError
    ├── VoceaProductUnavailableError
    ├── VoceaConnectionError
    │   └── VoceaTimeoutError
    ├── VoceaWebhookVerificationError
    └── VoceaAPIError                  (respuesta HTTP no 2xx)
        ├── BadRequestError            400, 413, 415, 422
        ├── AuthenticationError        401
        ├── PaymentRequiredError       402
        ├── PermissionDeniedError      403
        │   ├── InsufficientScopeError     code = insufficient_scope
        │   ├── ApiKeyNotAllowedError      code = api_key_not_allowed
        │   └── ProductNotEntitledError    code = product_not_entitled
        ├── NotFoundError              404
        ├── ConflictError              409
        ├── RateLimitError             429
        └── ServerError                5xx
            └── ServiceUnavailableError    503

Los argumentos inválidos detectados sin red (p. ej. `voice_id` y
`provider_voice_id` a la vez) son `ValueError`/`TypeError`, no `VoceaError`.
"""

from __future__ import annotations

import json
from typing import Any, Mapping

__all__ = [
    "VoceaError",
    "VoceaConfigError",
    "VoceaDiscoveryError",
    "VoceaProductUnavailableError",
    "VoceaConnectionError",
    "VoceaTimeoutError",
    "VoceaWebhookVerificationError",
    "VoceaAPIError",
    "BadRequestError",
    "AuthenticationError",
    "PaymentRequiredError",
    "PermissionDeniedError",
    "InsufficientScopeError",
    "ApiKeyNotAllowedError",
    "ProductNotEntitledError",
    "NotFoundError",
    "ConflictError",
    "RateLimitError",
    "ServerError",
    "ServiceUnavailableError",
]


class VoceaError(Exception):
    """Base de todo lo que lanza el SDK."""


class VoceaConfigError(VoceaError):
    """Opciones inválidas al construir el cliente (sin red)."""


class VoceaDiscoveryError(VoceaError):
    """Documento de descubrimiento ilegible, de otra versión o inalcanzable."""


class VoceaProductUnavailableError(VoceaError):
    """El `code` del producto no está en el descubrimiento."""

    def __init__(self, product: str, account_url: str = "") -> None:
        self.product = product
        self.account_url = account_url
        where = f" de {account_url}" if account_url else ""
        super().__init__(f"el producto «{product}» no está publicado en el descubrimiento{where}")


class VoceaConnectionError(VoceaError):
    """Fallo de red; la causa va encadenada en `__cause__`."""


class VoceaTimeoutError(VoceaConnectionError):
    """La petición agotó su tiempo."""


class VoceaWebhookVerificationError(VoceaError):
    """La firma o la marca de tiempo de un webhook no son válidas."""


# Texto fijo por estado cuando la API no manda `message`.
_STATUS_TEXT: dict[int, str] = {
    400: "Petición inválida",
    401: "API key ausente, inválida o revocada",
    402: "Saldo insuficiente",
    403: "Sin permiso para esta operación",
    404: "No encontrado",
    405: "Método no permitido",
    409: "Conflicto con el estado actual del recurso",
    413: "Cuerpo demasiado grande",
    415: "Tipo de contenido no soportado",
    422: "Datos no procesables",
    429: "Demasiadas peticiones",
    500: "Error interno del servidor",
    502: "Pasarela defectuosa",
    503: "Servicio no disponible",
    504: "Tiempo de espera de la pasarela agotado",
}

# Código normalizado cuando la API no manda ninguno.
_STATUS_CODE: dict[int, str] = {
    400: "bad_request",
    401: "unauthenticated",
    402: "payment_required",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    415: "unsupported_media_type",
    422: "unprocessable_entity",
    429: "rate_limited",
    500: "internal_error",
    502: "bad_gateway",
    503: "service_unavailable",
    504: "gateway_timeout",
}


class VoceaAPIError(VoceaError):
    """Respuesta HTTP no 2xx de la cuenta, de Speech o de Calls."""

    def __init__(
        self,
        *,
        status: int,
        code: str,
        raw_code: str = "",
        message: str = "",
        field: str | None = None,
        details: dict[str, Any] | None = None,
        product: str = "",
        request_id: str | None = None,
        retry_after: float | None = None,
        body: Any = None,
    ) -> None:
        self.status = status
        self.code = code
        self.raw_code = raw_code
        self.message = message
        self.field = field
        self.details: dict[str, Any] = details if details is not None else {}
        self.product = product
        self.request_id = request_id
        self.retry_after = retry_after
        self.body = body
        super().__init__(self._render())

    def _render(self) -> str:
        text = f"vocea: {self.product or '-'} {self.status} {self.code}: {self.message}"
        scope = getattr(self, "required_scope", None)
        if scope:
            text += f" (scope: {scope})"
        if self.request_id:
            text += f" [request_id={self.request_id}]"
        return text

    def __str__(self) -> str:
        return self._render()


class BadRequestError(VoceaAPIError):
    """400, 413, 415 y 422."""


class AuthenticationError(VoceaAPIError):
    """401: clave ausente, inválida, revocada o caducada."""


class PaymentRequiredError(VoceaAPIError):
    """402: saldo o límite (insufficient_balance, spend_limit_reached…)."""


class PermissionDeniedError(VoceaAPIError):
    """403 genérico."""


class InsufficientScopeError(PermissionDeniedError):
    """`insufficient_scope`: a la clave le falta un ámbito."""

    @property
    def required_scope(self) -> str | None:
        scope = self.details.get("scope")
        return scope if isinstance(scope, str) else None


class ApiKeyNotAllowedError(PermissionDeniedError):
    """`api_key_not_allowed`: la ruta no admite claves de API."""


class ProductNotEntitledError(PermissionDeniedError):
    """`product_not_entitled`: la organización no tiene el producto."""


class NotFoundError(VoceaAPIError):
    """404."""


class ConflictError(VoceaAPIError):
    """409."""


class RateLimitError(VoceaAPIError):
    """429; `retry_after` en segundos."""


class ServerError(VoceaAPIError):
    """5xx."""


class ServiceUnavailableError(ServerError):
    """503."""


def _select_class(status: int, code: str) -> type[VoceaAPIError]:
    if code == "insufficient_scope":
        return InsufficientScopeError
    if code == "api_key_not_allowed":
        return ApiKeyNotAllowedError
    if code == "product_not_entitled":
        return ProductNotEntitledError
    if status in (400, 413, 415, 422):
        return BadRequestError
    if status == 401:
        return AuthenticationError
    if status == 402:
        return PaymentRequiredError
    if status == 403:
        return PermissionDeniedError
    if status == 404:
        return NotFoundError
    if status == 409:
        return ConflictError
    if status == 429:
        return RateLimitError
    if status == 503:
        return ServiceUnavailableError
    if status >= 500:
        return ServerError
    return VoceaAPIError


def build_api_error(
    *,
    status: int,
    content: bytes,
    product: str,
    request_id: str | None,
    retry_after: float | None,
) -> VoceaAPIError:
    """Traduce el cuerpo de una respuesta de error (§6.2 del diseño).

    Entiende los tres formatos reales: `{"error": {...}}` (cuenta y Calls),
    `{"statusCode", "errorCode", "details"}` (Speech) y cualquier otro (HTML de
    Cloudflare, cuerpo vacío…), que se conserva como texto recortado a 2 KiB.
    """
    body: Any
    try:
        body = json.loads(content) if content else None
    except ValueError:
        body = None
    raw_code = ""
    message = ""
    field: str | None = None
    details: dict[str, Any] = {}
    if isinstance(body, Mapping):
        err = body.get("error")
        if isinstance(err, Mapping):
            raw_code = _text(err.get("code"))
            message = _text(err.get("message"))
            field = err.get("field") if isinstance(err.get("field"), str) else None
            if isinstance(err.get("details"), Mapping):
                details = dict(err["details"])
        else:
            raw_code = _text(body.get("errorCode"))
            if isinstance(body.get("details"), Mapping):
                details = dict(body["details"])
            msg = body.get("message")
            if isinstance(msg, str):
                message = msg
            elif isinstance(msg, list):
                message = ", ".join(str(m) for m in msg)
    elif body is None:
        body = content[:2048].decode("utf-8", errors="replace")
    if retry_after is None:
        value = details.get("retry_after_s")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            retry_after = float(value)
    code = raw_code.lower() if raw_code else _STATUS_CODE.get(status, f"http_{status}")
    if not message:
        message = _STATUS_TEXT.get(status, f"Error HTTP {status}")
    cls = _select_class(status, code)
    return cls(
        status=status,
        code=code,
        raw_code=raw_code,
        message=message,
        field=field,
        details=details,
        product=product,
        request_id=request_id,
        retry_after=retry_after,
        body=body,
    )


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""
