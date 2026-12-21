from __future__ import annotations

import copy
import threading
import time
from typing import Any

import httpx
import pytest
from vocea_sdk import (
    VoceaClient,
    VoceaConnectionError,
    VoceaDiscoveryError,
    VoceaProductUnavailableError,
)

from tests.conftest import (
    ACCOUNT,
    ACCOUNT_API,
    CALLS,
    DISCOVERY_DOC,
    DISCOVERY_URL,
    SPEECH,
    FakeApi,
    FakeClock,
    Seq,
)


def doc(**changes: Any) -> dict[str, Any]:
    d = copy.deepcopy(DISCOVERY_DOC)
    d.update(changes)
    return d


def test_pide_el_documento_sin_clave(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/providers", [])
    client.speech.providers.list()
    (req,) = api.discovery_requests
    assert "authorization" not in req.headers
    assert req.headers["accept"] == "application/json"
    assert req.url.path == "/.well-known/vocea.json"
    # y la API sí lleva la clave
    assert "authorization" in api.api_requests[0].headers


def test_una_sola_peticion_para_muchas_llamadas_concurrentes(api: FakeApi, make_client) -> None:  # type: ignore[no-untyped-def]
    started = threading.Event()

    def slow(request: httpx.Request) -> httpx.Response:
        started.set()
        time.sleep(0.15)
        return httpx.Response(200, json=DISCOVERY_DOC, headers={"Cache-Control": "max-age=60"})

    api.discovery = slow
    api.get(f"{SPEECH}/providers", [])
    c = make_client()
    errors: list[BaseException] = []

    def work() -> None:
        try:
            c.speech.providers.list()
        except BaseException as exc:  # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=work) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert len(api.discovery_requests) == 1
    assert len(api.api_requests) == 20


def test_cache_vive_max_age_y_revalida_con_etag(
    api: FakeApi, client: VoceaClient, clock: FakeClock
) -> None:
    api.get(f"{SPEECH}/providers", [])
    client.speech.providers.list()
    clock.advance(59)
    client.speech.providers.list()
    assert len(api.discovery_requests) == 1
    clock.advance(2)

    def revalidate(request: httpx.Request) -> httpx.Response:
        assert request.headers["if-none-match"] == '"abcdef0123456789"'
        return httpx.Response(304, headers={"Cache-Control": "max-age=120"})

    api.discovery = revalidate
    client.speech.providers.list()
    assert len(api.discovery_requests) == 2
    clock.advance(100)  # la vida se renovó con el max-age del 304 (120 s)
    client.speech.providers.list()
    assert len(api.discovery_requests) == 2


@pytest.mark.parametrize(
    ("cache_control", "ttl"),
    [("max-age=5", 30), ("max-age=99999", 3600), (None, 300), ("public", 300)],
)
def test_vida_acotada(
    api: FakeApi, client: VoceaClient, clock: FakeClock, cache_control: str | None, ttl: int
) -> None:
    headers = {"Cache-Control": cache_control} if cache_control else {}
    api.discovery = httpx.Response(200, json=DISCOVERY_DOC, headers=headers)
    api.get(f"{SPEECH}/providers", [])
    client.speech.providers.list()
    clock.advance(ttl - 1)
    client.speech.providers.list()
    assert len(api.discovery_requests) == 1
    clock.advance(2)
    client.speech.providers.list()
    assert len(api.discovery_requests) == 2


def test_copia_caducada_se_usa_si_falla_la_revalidacion(
    api: FakeApi, client: VoceaClient, clock: FakeClock
) -> None:
    api.get(f"{SPEECH}/providers", [])
    client.speech.providers.list()
    clock.advance(61)
    api.discovery = httpx.Response(503)
    client.speech.providers.list()  # sin error
    assert len(api.discovery_requests) == 2
    # no se reintenta antes de 30 s
    clock.advance(10)
    client.speech.providers.list()
    assert len(api.discovery_requests) == 2
    clock.advance(25)
    client.speech.providers.list()
    assert len(api.discovery_requests) == 3


def test_copia_de_mas_de_24h_ya_no_vale(
    api: FakeApi, client: VoceaClient, clock: FakeClock
) -> None:
    api.get(f"{SPEECH}/providers", [])
    client.speech.providers.list()
    clock.advance(60 + 24 * 3600 + 1)
    api.discovery = httpx.ConnectError("sin red")
    with pytest.raises(VoceaDiscoveryError, match="no se pudo leer el descubrimiento de"):
        client.speech.providers.list()


def test_sin_copia_el_fallo_es_un_error(api: FakeApi, client: VoceaClient) -> None:
    api.discovery = httpx.Response(500)
    with pytest.raises(VoceaDiscoveryError, match=ACCOUNT):
        client.speech.providers.list()


def test_version_no_soportada(api: FakeApi, client: VoceaClient) -> None:
    api.discovery = httpx.Response(200, json=doc(version=2))
    with pytest.raises(VoceaDiscoveryError, match="versión del descubrimiento no soportada"):
        client.discovery()


@pytest.mark.parametrize(
    "bad",
    [
        {"version": 1, "account": {"api_base_url": "no-es-url"}, "products": []},
        {"version": 1, "account": {}, "products": []},
        {"version": 1, "account": {"api_base_url": ACCOUNT_API}, "products": "x"},
        [],
    ],
)
def test_documentos_invalidos(api: FakeApi, client: VoceaClient, bad: Any) -> None:
    api.discovery = httpx.Response(200, json=bad)
    with pytest.raises(VoceaDiscoveryError):
        client.discovery()


def test_json_ilegible(api: FakeApi, client: VoceaClient) -> None:
    api.discovery = httpx.Response(200, content=b"<html>")
    with pytest.raises(VoceaDiscoveryError):
        client.discovery()


def test_elemento_mal_formado_se_ignora(api: FakeApi, client: VoceaClient) -> None:
    d = doc()
    d["products"] = [{"code": "", "api_base_url": "x"}, 5, {"code": "x"}, *d["products"]]
    api.discovery = httpx.Response(200, json=d)
    assert [p.code for p in client.products()] == ["calls", "speech"]


def test_campos_nuevos_se_ignoran_y_las_barras_finales_se_quitan(
    api: FakeApi, client: VoceaClient
) -> None:
    d = doc(extra="x")
    d["products"][1]["api_base_url"] = SPEECH + "/"
    api.discovery = httpx.Response(200, json=d)
    document = client.discovery()
    assert document.raw["extra"] == "x"
    assert document.products[1].api_base_url == SPEECH
    assert document.account.api_base_url == ACCOUNT_API


def test_producto_ausente_no_toca_ningun_otro_host(api: FakeApi, client: VoceaClient) -> None:
    d = doc()
    d["products"] = [p for p in d["products"] if p["code"] != "speech"]
    api.discovery = httpx.Response(200, json=d)
    with pytest.raises(VoceaProductUnavailableError) as info:
        client.speech.providers.list()
    assert info.value.product == "speech"
    assert "«speech»" in str(info.value) and ACCOUNT in str(info.value)
    assert api.api_requests == []


def test_producto_que_reaparece_funciona_sin_reiniciar(
    api: FakeApi, client: VoceaClient, clock: FakeClock
) -> None:
    d = doc()
    d["products"] = [p for p in d["products"] if p["code"] != "speech"]
    api.discovery = httpx.Response(200, json=d)
    with pytest.raises(VoceaProductUnavailableError):
        client.speech.providers.list()
    api.discovery = httpx.Response(200, json=DISCOVERY_DOC)
    api.get(f"{SPEECH}/providers", [])
    clock.advance(301)  # sin max-age la vida es de 300 s
    assert client.speech.providers.list() == []


def test_base_http_remota_se_trata_como_ausente(api: FakeApi, client: VoceaClient) -> None:
    d = doc()
    d["products"][1]["api_base_url"] = "http://speech.test/api/v1"
    api.discovery = httpx.Response(200, json=d)
    with pytest.raises(VoceaProductUnavailableError):
        client.speech.providers.list()
    assert api.api_requests == []


def test_en_modo_local_se_admite_http_a_localhost(make_client) -> None:  # type: ignore[no-untyped-def]
    local = "http://localhost:4000"
    d = doc()
    d["account"]["api_base_url"] = f"{local}/api/v1"
    d["products"] = [
        {"code": "speech", "api_base_url": "http://127.0.0.1:4001/api/v1"},
        {"code": "calls", "api_base_url": "http://remoto.example/api/v1"},
    ]
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        if request.url.path.endswith("vocea.json"):
            return httpx.Response(200, json=d)
        return httpx.Response(200, json=[])

    http = httpx.Client(transport=httpx.MockTransport(handler))
    c = make_client(account_url=local, http_client=http)
    c.speech.providers.list()
    assert seen[-1] == "http://127.0.0.1:4001/api/v1/providers"
    with pytest.raises(VoceaProductUnavailableError):
        c.calls.templates.list()


def test_host_movido_reintenta_en_la_base_nueva(
    api: FakeApi, client: VoceaClient, clock: FakeClock
) -> None:
    moved = "https://speech-nuevo.test/api/v1"
    api.get(f"{SPEECH}/providers", httpx.ConnectError("conexión rechazada"))
    api.get(f"{moved}/providers", [{"id": "p1", "name": "inworld", "label": "Standard"}])
    moved_doc = doc()
    moved_doc["products"][1]["api_base_url"] = moved
    api.discovery = Seq(
        httpx.Response(200, json=DISCOVERY_DOC), httpx.Response(200, json=moved_doc)
    )
    providers = client.speech.providers.list()
    assert providers[0].id == "p1"
    assert len(api.discovery_requests) == 2
    assert len(api.sleeps) == 1


def test_conexion_rechazada_sin_cambio_agota_reintentos(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{SPEECH}/providers", httpx.ConnectError("rechazada"))
    with pytest.raises(VoceaConnectionError):
        client.speech.providers.list()
    assert len(api.to("GET", f"{SPEECH}/providers")) == 3
    # el refresco forzado solo ocurre una vez
    assert len(api.discovery_requests) == 2


def test_refresh_discovery_salta_la_cache_y_es_estricto(api: FakeApi, client: VoceaClient) -> None:
    client.discovery()
    client.refresh_discovery()
    assert len(api.discovery_requests) == 2
    api.discovery = httpx.Response(500)
    with pytest.raises(VoceaDiscoveryError):
        client.refresh_discovery()


def test_discovery_products_y_cuenta(client: VoceaClient) -> None:
    d = client.discovery()
    assert d.version == 1
    assert d.account.api_base_url == ACCOUNT_API
    assert {p.code for p in client.products()} == {"calls", "speech"}
    assert next(p for p in client.products() if p.code == "calls").api_base_url == CALLS


def test_la_url_del_documento(api: FakeApi, client: VoceaClient) -> None:
    client.discovery()
    assert str(api.discovery_requests[0].url) == DISCOVERY_URL
