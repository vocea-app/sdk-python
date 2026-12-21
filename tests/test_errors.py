from __future__ import annotations

import pytest
from vocea_sdk import (
    ApiKeyNotAllowedError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    InsufficientScopeError,
    NotFoundError,
    PaymentRequiredError,
    PermissionDeniedError,
    ProductNotEntitledError,
    RateLimitError,
    ServerError,
    ServiceUnavailableError,
    VoceaAPIError,
    VoceaClient,
    VoceaError,
)

from tests.conftest import ACCOUNT_API, CALLS, KEY, SPEECH, FakeApi, account_error, error


def test_jerarquia() -> None:
    assert issubclass(InsufficientScopeError, PermissionDeniedError)
    assert issubclass(ApiKeyNotAllowedError, PermissionDeniedError)
    assert issubclass(ProductNotEntitledError, PermissionDeniedError)
    assert issubclass(ServiceUnavailableError, ServerError)
    assert issubclass(PermissionDeniedError, VoceaAPIError)
    assert issubclass(VoceaAPIError, VoceaError)


def test_formato_de_la_cuenta_y_calls(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{ACCOUNT_API}/me",
        error(
            403,
            {
                "error": {
                    "code": "insufficient_scope",
                    "message": "falta el ámbito",
                    "field": "scope",
                    "details": {"scope": "account:wallet.read"},
                }
            },
            {"X-Request-Id": "req-1"},
        ),
    )
    with pytest.raises(InsufficientScopeError) as info:
        client.account.me()
    e = info.value
    assert (e.status, e.code, e.raw_code) == (403, "insufficient_scope", "insufficient_scope")
    assert e.message == "falta el ámbito"
    assert e.field == "scope"
    assert e.details == {"scope": "account:wallet.read"}
    assert e.required_scope == "account:wallet.read"
    assert e.request_id == "req-1"
    assert e.product == "account"
    assert e.retry_after is None
    assert str(e) == (
        "vocea: account 403 insufficient_scope: falta el ámbito "
        "(scope: account:wallet.read) [request_id=req-1]"
    )


def test_formato_de_speech_con_codigo(api: FakeApi, client: VoceaClient) -> None:
    api.post(
        f"{SPEECH}/audios/generate",
        error(
            402,
            {
                "statusCode": 402,
                "errorCode": "INSUFFICIENT_BALANCE",
                "details": {"required": 0.5, "available": 0.1},
            },
        ),
    )
    with pytest.raises(PaymentRequiredError) as info:
        client.speech.audios.generate(text="x", language_code="es", voice_id="v")
    e = info.value
    assert e.raw_code == "INSUFFICIENT_BALANCE"
    assert e.code == "insufficient_balance"
    assert e.details == {"required": 0.5, "available": 0.1}
    assert e.message == "Saldo insuficiente"
    assert e.product == "speech"
    assert e.body["statusCode"] == 402


@pytest.mark.parametrize(
    ("status", "code", "cls"),
    [
        (400, "bad_request", BadRequestError),
        (401, "unauthenticated", AuthenticationError),
        (402, "payment_required", PaymentRequiredError),
        (403, "forbidden", PermissionDeniedError),
        (404, "not_found", NotFoundError),
        (409, "conflict", ConflictError),
        (413, "payload_too_large", BadRequestError),
        (415, "unsupported_media_type", BadRequestError),
        (422, "unprocessable_entity", BadRequestError),
        (429, "rate_limited", RateLimitError),
        (500, "internal_error", ServerError),
        (502, "bad_gateway", ServerError),
        (503, "service_unavailable", ServiceUnavailableError),
        (504, "gateway_timeout", ServerError),
        (418, "http_418", VoceaAPIError),
    ],
)
def test_solo_statuscode_normaliza_por_estado(
    api: FakeApi,
    make_client,
    status: int,
    code: str,
    cls: type,  # type: ignore[no-untyped-def]
) -> None:
    api.get(f"{SPEECH}/voices/v1", error(status, {"statusCode": status}))
    with pytest.raises(cls) as info:
        make_client(max_retries=0).speech.voices.get("v1")
    assert type(info.value) is cls
    assert info.value.code == code
    assert info.value.raw_code == ""
    assert info.value.message


def test_html_de_cloudflare(api: FakeApi, make_client) -> None:  # type: ignore[no-untyped-def]
    html = "<html><body>" + "x" * 5000 + "</body></html>"
    api.get(f"{SPEECH}/voices/v1", error(502, html))
    with pytest.raises(ServerError) as info:
        make_client(max_retries=0).speech.voices.get("v1")
    assert info.value.code == "bad_gateway"
    assert info.value.raw_code == ""
    assert isinstance(info.value.body, str) and len(info.value.body) == 2048


def test_cuerpo_vacio(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/voices/v1", error(404))
    with pytest.raises(NotFoundError) as info:
        client.speech.voices.get("v1")
    assert info.value.code == "not_found"


@pytest.mark.parametrize(
    ("code", "cls"),
    [
        ("api_key_not_allowed", ApiKeyNotAllowedError),
        ("product_not_entitled", ProductNotEntitledError),
    ],
)
def test_clases_por_codigo(api: FakeApi, client: VoceaClient, code: str, cls: type) -> None:
    api.get(f"{CALLS}/templates", account_error(403, code))
    with pytest.raises(cls):
        client.calls.templates.list()


def test_clase_por_codigo_en_mayusculas_de_speech(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{SPEECH}/voices/v1",
        error(
            403,
            {
                "statusCode": 403,
                "errorCode": "INSUFFICIENT_SCOPE",
                "details": {"scope": "speech:read"},
            },
        ),
    )
    with pytest.raises(InsufficientScopeError) as info:
        client.speech.voices.get("v1")
    assert info.value.required_scope == "speech:read"


def test_organization_not_found_de_speech_es_403(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{SPEECH}/voices/v1",
        error(403, {"statusCode": 403, "errorCode": "ORGANIZATION_NOT_FOUND"}),
    )
    with pytest.raises(PermissionDeniedError) as info:
        client.speech.voices.get("v1")
    assert type(info.value) is PermissionDeniedError


def test_retry_after_desde_details(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{ACCOUNT_API}/me",
        account_error(429, "rate_limited", details={"retry_after_s": 90}),
    )
    with pytest.raises(RateLimitError) as info:
        client.account.me()
    assert info.value.retry_after == 90.0


def test_errores_nunca_contienen_la_clave(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{ACCOUNT_API}/me", account_error(401, "unauthenticated", "clave inválida"))
    with pytest.raises(AuthenticationError) as info:
        client.account.me()
    assert KEY not in str(info.value)
    assert KEY not in repr(info.value)
    assert KEY not in repr(client)
    assert KEY not in repr(info.value.__dict__)


def test_mensaje_de_validacion_en_lista(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{SPEECH}/voices/v1",
        error(400, {"statusCode": 400, "message": ["name must be a string", "x too long"]}),
    )
    with pytest.raises(BadRequestError) as info:
        client.speech.voices.get("v1")
    assert info.value.message == "name must be a string, x too long"
