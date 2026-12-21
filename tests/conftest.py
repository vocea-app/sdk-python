"""Servidor falso: sirve a la vez el descubrimiento y las tres APIs sobre
`httpx.MockTransport`. Sin red, sin respx."""

from __future__ import annotations

import json
import random
import re
from typing import Any, Callable
from urllib.parse import urlsplit

import httpx
import pytest
from vocea_sdk import VoceaClient

KEY = "vca_" + "0123456789abcdef" * 4
ACCOUNT = "https://account.test"
ACCOUNT_API = f"{ACCOUNT}/api/v1"
SPEECH = "https://speech.test/api/v1"
CALLS = "https://calls.test/api/v1"
DISCOVERY_URL = f"{ACCOUNT}/.well-known/vocea.json"

DISCOVERY_DOC: dict[str, Any] = {
    "version": 1,
    "account": {"api_base_url": ACCOUNT_API, "app_url": ACCOUNT},
    "products": [
        {"code": "calls", "name": "Calls", "api_base_url": CALLS, "app_url": "https://calls.test"},
        {
            "code": "speech",
            "name": "Speech",
            "api_base_url": SPEECH,
            "app_url": "https://speech.test",
        },
    ],
}


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class Seq(list):  # type: ignore[type-arg]
    """Respuestas que se consumen en orden (la última se repite)."""

    def __init__(self, *items: Any) -> None:
        super().__init__(items)


class FakeApi:
    """Rutas registradas por (método, URL sin query). Una respuesta puede ser un
    `httpx.Response`, un `dict`/`list` (200 JSON), un `Exception` (se lanza) o
    una función `request -> respuesta`; una lista de ellas se consume en orden
    (la última se repite)."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.sleeps: list[float] = []
        self._routes: dict[tuple[str, str], Any] = {}
        self.discovery: Any = self._default_discovery

    # -- registro -------------------------------------------------------

    def route(self, method: str, url: str, response: Any) -> None:
        self._routes[(method.upper(), url)] = response

    def get(self, url: str, response: Any) -> None:
        self.route("GET", url, response)

    def post(self, url: str, response: Any) -> None:
        self.route("POST", url, response)

    # -- manejo ---------------------------------------------------------

    @staticmethod
    def _default_discovery(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=DISCOVERY_DOC,
            headers={"Cache-Control": "public, max-age=60", "ETag": '"abcdef0123456789"'},
        )

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = str(request.url.copy_with(query=None, fragment=None))
        if url == DISCOVERY_URL:
            return self._resolve(self.discovery, request)
        key = (request.method, url)
        if key not in self._routes:
            raise AssertionError(f"petición inesperada: {request.method} {request.url}")
        return self._resolve(self._routes[key], request)

    def _resolve(self, spec: Any, request: httpx.Request) -> httpx.Response:
        if isinstance(spec, Seq):
            item = spec.pop(0) if len(spec) > 1 else spec[0]
            return self._resolve(item, request)
        if callable(spec):
            return self._resolve(spec(request), request)
        if isinstance(spec, BaseException):
            raise spec
        if isinstance(spec, httpx.Response):
            return spec
        return httpx.Response(200, json=spec)

    # -- consulta -------------------------------------------------------

    def to(self, method: str, url: str) -> list[httpx.Request]:
        return [
            r
            for r in self.requests
            if r.method == method and str(r.url.copy_with(query=None)) == url
        ]

    def last(self, method: str, url: str) -> httpx.Request:
        found = self.to(method, url)
        assert found, f"no hubo {method} {url}"
        return found[-1]

    @property
    def discovery_requests(self) -> list[httpx.Request]:
        return [r for r in self.requests if str(r.url) == DISCOVERY_URL]

    @property
    def api_requests(self) -> list[httpx.Request]:
        return [r for r in self.requests if str(r.url) != DISCOVERY_URL]


def error(status: int, body: Any = None, headers: dict[str, str] | None = None) -> httpx.Response:
    if isinstance(body, (bytes, str)):
        return httpx.Response(status, content=body, headers=headers)
    return httpx.Response(status, json=body, headers=headers)


def account_error(status: int, code: str, message: str = "x", **extra: Any) -> httpx.Response:
    headers = extra.pop("headers", None)
    return httpx.Response(
        status, json={"error": {"code": code, "message": message, **extra}}, headers=headers
    )


def body_of(request: httpx.Request) -> Any:
    return json.loads(request.content)


def query_of(request: httpx.Request) -> dict[str, str]:
    return dict(request.url.params)


def multipart_parts(request: httpx.Request) -> list[tuple[str, str | None, bytes]]:
    """`(nombre, archivo|None, contenido)` de cada parte, en orden."""
    ctype = request.headers["content-type"]
    assert ctype.startswith("multipart/form-data")
    boundary = re.search(r"boundary=([^;]+)", ctype)
    assert boundary
    sep = b"--" + boundary.group(1).strip('"').encode()
    parts: list[tuple[str, str | None, bytes]] = []
    for chunk in request.content.split(sep)[1:]:
        if chunk.strip() == b"--":
            continue
        head, _, content = chunk.partition(b"\r\n\r\n")
        content = content[:-2] if content.endswith(b"\r\n") else content
        name = re.search(rb'name="([^"]*)"', head)
        filename = re.search(rb'filename="([^"]*)"', head)
        assert name
        parts.append(
            (name.group(1).decode(), filename.group(1).decode() if filename else None, content)
        )
    return parts


@pytest.fixture
def api() -> FakeApi:
    return FakeApi()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def make_client(api: FakeApi, clock: FakeClock) -> Callable[..., VoceaClient]:
    def make(**kwargs: Any) -> VoceaClient:
        kwargs.setdefault("api_key", KEY)
        kwargs.setdefault("account_url", ACCOUNT)
        kwargs.setdefault("http_client", httpx.Client(transport=httpx.MockTransport(api.handler)))
        client = VoceaClient(**kwargs)
        t = client._transport
        t.sleep = api.sleeps.append
        t.rng = random.Random(7)
        t.clock = clock
        t.wall = lambda: 1_700_000_000.0
        return client

    return make


@pytest.fixture
def client(make_client: Callable[..., VoceaClient]) -> VoceaClient:
    return make_client()


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VOCEA_API_KEY", raising=False)
    monkeypatch.delenv("VOCEA_ACCOUNT_URL", raising=False)


def host_of(request: httpx.Request) -> str:
    return urlsplit(str(request.url)).netloc
