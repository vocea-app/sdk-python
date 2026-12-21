from __future__ import annotations

import httpx
import pytest
from vocea_sdk import VoceaClient, VoceaConfigError, __version__

from tests.conftest import ACCOUNT, ACCOUNT_API, KEY, FakeApi


def test_sin_clave_falla(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(VoceaConfigError, match="falta la clave"):
        VoceaClient()


def test_clave_vacia_falla() -> None:
    with pytest.raises(VoceaConfigError):
        VoceaClient(api_key="")


def test_clave_sin_prefijo_falla() -> None:
    with pytest.raises(VoceaConfigError, match="no es una clave de API de Vocea"):
        VoceaClient(api_key="sk_abc")


def test_lee_variables_de_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VOCEA_API_KEY", KEY)
    monkeypatch.setenv("VOCEA_ACCOUNT_URL", "https://qa-account.vocea.app/")
    c = VoceaClient()
    assert c._transport.api_key == KEY
    assert c._transport.account_url == "https://qa-account.vocea.app"


def test_argumento_gana_a_la_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VOCEA_ACCOUNT_URL", "https://otra.example")
    c = VoceaClient(api_key=KEY, account_url="https://uno.example")
    assert c._transport.account_url == "https://uno.example"


def test_url_por_omision() -> None:
    assert VoceaClient(api_key=KEY)._transport.account_url == "https://account.vocea.app"


@pytest.mark.parametrize("url", ["http://account.example", "ftp://x", "account.vocea.app"])
def test_http_no_local_falla(url: str) -> None:
    with pytest.raises(VoceaConfigError):
        VoceaClient(api_key=KEY, account_url=url)


@pytest.mark.parametrize(
    "url", ["http://localhost:8080", "http://127.0.0.1:3000", "http://[::1]:3000"]
)
def test_http_local_se_admite(url: str) -> None:
    VoceaClient(api_key=KEY, account_url=url)


def test_opciones_invalidas() -> None:
    with pytest.raises(VoceaConfigError):
        VoceaClient(api_key=KEY, max_retries=-1)
    with pytest.raises(VoceaConfigError):
        VoceaClient(api_key=KEY, timeout=0)


def test_construir_no_hace_red(api: FakeApi, make_client) -> None:  # type: ignore[no-untyped-def]
    make_client()
    assert api.requests == []


def test_repr_no_muestra_la_clave() -> None:
    c = VoceaClient(api_key=KEY)
    text = repr(c)
    assert KEY not in text
    assert "vca_01234567…" in text


def test_cabeceras(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{ACCOUNT_API}/me", {"id": "u1"})
    api.post(f"{ACCOUNT_API}/x", {})
    client.account.me()
    client.request("account", "POST", "/x", json={"a": 1})
    get, post = api.api_requests
    assert get.headers["authorization"] == f"Bearer {KEY}"
    assert get.headers["accept"] == "application/json"
    assert get.headers["user-agent"].startswith(f"vocea-sdk-python/{__version__} python/")
    assert "httpx/" in get.headers["user-agent"]
    assert "content-type" not in get.headers
    assert post.headers["content-type"] == "application/json"
    assert "idempotency-key" not in post.headers
    assert not any(h.lower().startswith("x-") for h in post.headers)


def test_app_info_en_user_agent(api: FakeApi, make_client) -> None:  # type: ignore[no-untyped-def]
    api.get(f"{ACCOUNT_API}/me", {})
    make_client(app_info="mi-app/1.2.3").account.me()
    assert api.api_requests[0].headers["user-agent"].endswith(" mi-app/1.2.3")


def test_la_clave_nunca_va_en_la_query(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{ACCOUNT_API}/me", {})
    client.account.me()
    assert KEY not in str(api.api_requests[0].url)


def test_context_manager_cierra_su_cliente_pero_no_el_ajeno(api: FakeApi) -> None:
    own = VoceaClient(api_key=KEY)
    with own:
        pass
    assert own._transport.client.is_closed
    foreign = httpx.Client(transport=httpx.MockTransport(api.handler))
    with VoceaClient(api_key=KEY, account_url=ACCOUNT, http_client=foreign):
        pass
    assert not foreign.is_closed
    foreign.close()


def test_puerta_generica_204(api: FakeApi, client: VoceaClient) -> None:
    api.route("DELETE", "https://speech.test/api/v1/algo", httpx_response(204))
    assert client.request("speech", "DELETE", "/algo") is None


def httpx_response(status: int) -> httpx.Response:
    return httpx.Response(status)
