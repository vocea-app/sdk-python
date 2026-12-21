from __future__ import annotations

import httpx
import pytest
from vocea_sdk import (
    BadRequestError,
    RateLimitError,
    ServerError,
    ServiceUnavailableError,
    VoceaClient,
    VoceaConnectionError,
    VoceaTimeoutError,
)

from tests.conftest import ACCOUNT_API, CALLS, SPEECH, FakeApi, Seq, account_error, error

OK_AUDIO = {"id": "a1", "audioUrl": "https://x/play.mp3"}
GEN = {"text": "Hola", "language_code": "es", "voice_id": "v1"}


def test_503_en_get_se_reintenta_y_acaba_bien(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/audios/a1", Seq(error(503, {"statusCode": 503}), OK_AUDIO))
    assert client.speech.audios.get("a1").id == "a1"
    assert len(api.to("GET", f"{SPEECH}/audios/a1")) == 2
    assert len(api.sleeps) == 1 and 0.25 <= api.sleeps[0] < 0.5 + 1e-9


def test_503_en_generate_no_se_reintenta(api: FakeApi, client: VoceaClient) -> None:
    api.post(f"{SPEECH}/audios/generate", error(503, {"statusCode": 503}))
    with pytest.raises(ServiceUnavailableError):
        client.speech.audios.generate(**GEN)
    assert len(api.to("POST", f"{SPEECH}/audios/generate")) == 1


def test_settlement_pending_no_se_reintenta_ni_en_get(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{SPEECH}/audios/a1",
        error(503, {"statusCode": 503, "errorCode": "SETTLEMENT_PENDING"}),
    )
    with pytest.raises(ServiceUnavailableError) as info:
        client.speech.audios.get("a1")
    assert info.value.code == "settlement_pending"
    assert len(api.to("GET", f"{SPEECH}/audios/a1")) == 1


def test_429_con_retry_after_se_reintenta_incluso_en_post(
    api: FakeApi, client: VoceaClient
) -> None:
    api.post(
        f"{SPEECH}/audios/generate",
        Seq(error(429, {"statusCode": 429}, {"Retry-After": "1"}), OK_AUDIO),
    )
    assert client.speech.audios.generate(**GEN).id == "a1"
    assert api.sleeps == [1.0]


def test_429_sin_retry_after_no_se_reintenta(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/audios/a1", error(429, {"statusCode": 429}))
    with pytest.raises(RateLimitError) as info:
        client.speech.audios.get("a1")
    assert info.value.retry_after is None
    assert len(api.to("GET", f"{SPEECH}/audios/a1")) == 1


def test_retry_after_mayor_de_60_no_se_reintenta(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{ACCOUNT_API}/me",
        account_error(429, "rate_limited", headers={"Retry-After": "120"}),
    )
    with pytest.raises(RateLimitError) as info:
        client.account.me()
    assert info.value.retry_after == 120.0
    assert api.sleeps == []


def test_retry_after_como_fecha_http(api: FakeApi, client: VoceaClient) -> None:
    # now = 1_700_000_000 -> Tue, 14 Nov 2023 22:13:20 GMT
    api.get(
        f"{ACCOUNT_API}/me",
        Seq(error(429, {}, {"Retry-After": "Tue, 14 Nov 2023 22:13:25 GMT"}), {"id": "u"}),
    )
    client.account.me()
    assert api.sleeps == [5.0]


def test_se_agotan_los_reintentos(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/audios/a1", error(502, "<html>bad gateway</html>"))
    with pytest.raises(ServerError) as info:
        client.speech.audios.get("a1")
    assert info.value.code == "bad_gateway"
    assert len(api.to("GET", f"{SPEECH}/audios/a1")) == 3
    assert len(api.sleeps) == 2


def test_max_retries_cero(api: FakeApi, make_client) -> None:  # type: ignore[no-untyped-def]
    api.get(f"{SPEECH}/audios/a1", error(503, {}))
    with pytest.raises(ServiceUnavailableError):
        make_client(max_retries=0).speech.audios.get("a1")
    assert len(api.to("GET", f"{SPEECH}/audios/a1")) == 1


def test_max_retries_del_cliente_manda_el_numero_de_intentos(api: FakeApi, make_client) -> None:  # type: ignore[no-untyped-def]
    api.get(f"{SPEECH}/audios/a1", error(503, {}))
    with pytest.raises(ServiceUnavailableError):
        make_client(max_retries=4).speech.audios.get("a1")
    assert len(api.to("GET", f"{SPEECH}/audios/a1")) == 5


def test_500_y_4xx_no_se_reintentan(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/audios/a1", error(500, {}))
    api.get(f"{SPEECH}/audios/a2", error(400, {"statusCode": 400}))
    with pytest.raises(ServerError):
        client.speech.audios.get("a1")
    with pytest.raises(BadRequestError):
        client.speech.audios.get("a2")
    assert len(api.api_requests) == 2


def test_delete_y_patch_no_se_reintentan_tras_enviar(api: FakeApi, client: VoceaClient) -> None:
    api.route("DELETE", f"{SPEECH}/audios/a1", error(503, {}))
    api.route("PATCH", f"{SPEECH}/voices/v1", error(503, {}))
    with pytest.raises(ServiceUnavailableError):
        client.speech.audios.delete("a1")
    with pytest.raises(ServiceUnavailableError):
        client.speech.voices.update("v1", name="x")
    assert len(api.api_requests) == 2


def test_timeout_solo_se_reintenta_en_metodos_seguros(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/audios/a1", Seq(httpx.ReadTimeout("lento"), OK_AUDIO))
    assert client.speech.audios.get("a1").id == "a1"
    api.post(f"{SPEECH}/audios/generate", httpx.ReadTimeout("lento"))
    with pytest.raises(VoceaTimeoutError):
        client.speech.audios.generate(**GEN)
    assert len(api.to("POST", f"{SPEECH}/audios/generate")) == 1


def test_conexion_cortada_tras_enviar(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/audios/a1", Seq(httpx.RemoteProtocolError("cortada"), OK_AUDIO))
    assert client.speech.audios.get("a1").id == "a1"
    api.post(f"{SPEECH}/audios/generate", httpx.RemoteProtocolError("cortada"))
    with pytest.raises(VoceaConnectionError):
        client.speech.audios.generate(**GEN)


def test_fallo_antes_de_enviar_se_reintenta_en_cualquier_metodo(
    api: FakeApi, client: VoceaClient
) -> None:
    api.post(f"{SPEECH}/audios/generate", Seq(httpx.ConnectError("dns"), OK_AUDIO))
    assert client.speech.audios.generate(**GEN).id == "a1"


CALL = {"id": "c1", "kind": "real", "status": "queued"}
CREATE = {"agent_id": "a", "to": "+573001112233", "authorized": True}


def test_calls_create_misma_idempotency_key_en_los_reintentos(
    api: FakeApi, client: VoceaClient
) -> None:
    url = f"{CALLS}/workspaces/w1/calls"
    api.post(
        url,
        Seq(
            account_error(503, "platform_unavailable"),
            error(200, CALL, {"Idempotency-Replayed": "true"}),
        ),
    )
    result = client.calls.calls.create("w1", **CREATE)
    keys = [r.headers["idempotency-key"] for r in api.to("POST", url)]
    assert len(keys) == 2 and keys[0] == keys[1]
    assert result.idempotency_key == keys[0]
    assert result.replayed is True


def test_calls_create_respeta_la_clave_dada_y_201_no_es_replay(
    api: FakeApi, client: VoceaClient
) -> None:
    url = f"{CALLS}/workspaces/w1/calls"
    api.post(url, error(201, CALL))
    result = client.calls.calls.create("w1", idempotency_key="mi-clave-1", **CREATE)
    assert api.last("POST", url).headers["idempotency-key"] == "mi-clave-1"
    assert result.idempotency_key == "mi-clave-1"
    assert result.replayed is False


def test_409_idempotency_in_progress_se_reintenta(api: FakeApi, client: VoceaClient) -> None:
    url = f"{CALLS}/workspaces/w1/calls"
    api.post(url, Seq(account_error(409, "idempotency_in_progress"), error(201, CALL)))
    client.calls.calls.create("w1", **CREATE)
    assert len(api.to("POST", url)) == 2


def test_409_otro_no_se_reintenta(api: FakeApi, client: VoceaClient) -> None:
    api.route("DELETE", f"{CALLS}/workspaces/w1/agents/a1", account_error(409, "agent_in_use"))
    with pytest.raises(Exception) as info:
        client.calls.agents.delete("w1", "a1")
    assert info.value.code == "agent_in_use"
    assert len(api.api_requests) == 1


def test_post_generico_con_clave_es_seguro(api: FakeApi, client: VoceaClient) -> None:
    api.post(f"{SPEECH}/x", Seq(error(503, {}), {"ok": True}))
    assert client.request("speech", "POST", "/x", json={}, idempotency_key="k") == {"ok": True}
    api.post(f"{SPEECH}/y", error(503, {}))
    with pytest.raises(ServiceUnavailableError):
        client.request("speech", "POST", "/y", json={})
