"""Los cuatro modelos de paginación (§2.6): 3 páginas y parada correcta."""

from __future__ import annotations

from typing import Any

import httpx
from vocea_sdk import VoceaClient

from tests.conftest import ACCOUNT_API, CALLS, SPEECH, FakeApi, query_of

WS = "w1"
W = f"{CALLS}/workspaces/{WS}"


def test_page_limit_speech_audios(api: FakeApi, client: VoceaClient) -> None:
    def handler(request: httpx.Request) -> dict[str, Any]:
        page = int(request.url.params["page"])
        assert request.url.params["limit"] == "2"
        items = {1: ["a", "b"], 2: ["c", "d"], 3: ["e"]}[page]
        return {"items": [{"id": i} for i in items], "total": 5, "page": page, "limit": 2}

    api.get(f"{SPEECH}/audios", handler)
    assert [a.id for a in client.speech.audios.list_all(limit=2)] == list("abcde")
    assert len(api.api_requests) == 3


def test_page_limit_para_cuando_page_por_limit_alcanza_total(
    api: FakeApi, client: VoceaClient
) -> None:
    api.get(
        f"{SPEECH}/voices", {"items": [{"id": "a"}, {"id": "b"}], "total": 4, "page": 1, "limit": 2}
    )
    assert [v.id for v in client.speech.voices.list_all(limit=2)] == ["a", "b", "a", "b"]
    assert len(api.api_requests) == 2


def test_page_limit_para_con_items_vacios(api: FakeApi, client: VoceaClient) -> None:
    def handler(request: httpx.Request) -> dict[str, Any]:
        if request.url.params["page"] == "1":
            return {"items": [{"id": "a"}], "total": 99, "page": 1, "limit": 100}
        return {"items": [], "total": 99, "page": 2, "limit": 100}

    api.get(f"{SPEECH}/stt/transcriptions", handler)
    assert [t.id for t in client.speech.stt.list_transcriptions_all()] == ["a"]
    assert query_of(api.api_requests[0]) == {"page": "1", "limit": "100"}


def test_speech_public_y_explore_respetan_filtros(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{SPEECH}/voices/public", {"items": [{"id": "p"}], "total": 1, "page": 1, "limit": 100}
    )
    api.get(
        f"{SPEECH}/voices/explore", {"items": [{"id": "e"}], "total": 1, "page": 1, "limit": 100}
    )
    assert [v.id for v in client.speech.voices.list_public_all(country_id="c")] == ["p"]
    assert query_of(api.api_requests[-1])["countryId"] == "c"
    assert [v.id for v in client.speech.voices.explore_all(gender="male")] == ["e"]
    assert query_of(api.api_requests[-1])["gender"] == "male"


def test_page_page_size_cuenta(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{ACCOUNT_API}/me", {"active_organization_id": "o"})

    def handler(request: httpx.Request) -> dict[str, Any]:
        page = int(request.url.params["page"])
        ids = {1: ["t1", "t2"], 2: ["t3", "t4"], 3: ["t5"]}[page]
        assert request.url.params["page_size"] == "2"
        assert request.url.params["type"] == "consumption"
        return {"items": [{"id": i} for i in ids], "page": page, "page_size": 2, "total": 5}

    api.get(f"{ACCOUNT_API}/organizations/o/wallet/transactions", handler)
    got = [
        t.id for t in client.account.wallet.list_transactions_all(page_size=2, type="consumption")
    ]
    assert got == ["t1", "t2", "t3", "t4", "t5"]


def test_limit_offset_calls(api: FakeApi, client: VoceaClient) -> None:
    def handler(request: httpx.Request) -> dict[str, Any]:
        offset = int(request.url.params["offset"])
        chunk = [{"id": f"c{i}"} for i in range(offset, min(offset + 2, 5))]
        return {"calls": chunk, "total": 5, "limit": 2, "offset": offset}

    api.get(f"{W}/calls", handler)
    assert [c.id for c in client.calls.calls.list_all(WS, limit=2)] == [f"c{i}" for i in range(5)]
    assert [query_of(r)["offset"] for r in api.api_requests] == ["0", "2", "4"]


def test_cursor_campanias_pedidos_rellamadas_notas(api: FakeApi, client: VoceaClient) -> None:
    def cursor_handler(key: str, prefix: str):  # type: ignore[no-untyped-def]
        def handler(request: httpx.Request) -> dict[str, Any]:
            cursor = request.url.params.get("cursor")
            order = [None, "k1", "k2"]
            idx = order.index(cursor)
            nxt = order[idx + 1] if idx + 1 < len(order) else None
            return {key: [{"id": f"{prefix}{idx}"}], "next_cursor": nxt}

        return handler

    api.get(f"{W}/campaigns", cursor_handler("campaigns", "ca"))
    api.get(f"{W}/campaigns/ca1/orders", cursor_handler("orders", "o"))
    api.get(f"{W}/callbacks", cursor_handler("items", "cb"))
    api.get(f"{W}/notes", cursor_handler("items", "n"))
    assert [x.id for x in client.calls.campaigns.list_all(WS, status="draft")] == [
        "ca0",
        "ca1",
        "ca2",
    ]
    assert query_of(api.api_requests[0]) == {"status": "draft", "limit": "200"}
    assert [x.id for x in client.calls.orders.list_all(WS, "ca1")] == ["o0", "o1", "o2"]
    assert [x.id for x in client.calls.callbacks.list_all(WS, status=["scheduled"])] == [
        "cb0",
        "cb1",
        "cb2",
    ]
    assert [x.id for x in client.calls.notes.list_all(WS)] == ["n0", "n1", "n2"]


def test_los_iteradores_son_perezosos(api: FakeApi, client: VoceaClient) -> None:
    it = client.speech.audios.list_all()
    assert api.requests == []
    api.get(f"{SPEECH}/audios", {"items": [], "total": 0, "page": 1, "limit": 100})
    assert list(it) == []
