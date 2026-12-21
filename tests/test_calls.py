from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from vocea_sdk import (
    UNSET,
    CallsAgent,
    CallsCallCreated,
    CallsCreateOrdersResult,
    CallsImport,
    CallsMetrics,
    CallsWorkspaceSummary,
    VoceaClient,
)

from tests.conftest import (
    CALLS,
    FakeApi,
    body_of,
    error,
    multipart_parts,
    query_of,
)

WS = "9a8b7c6d-1e2f-4a3b-8c4d-5e6f7a8b9c0d"
W = f"{CALLS}/workspaces/{WS}"
AGENT: dict[str, Any] = {
    "id": "ag1",
    "name": "Cobranza",
    "voice_id": "v1",
    "backup_voice_id": None,
    "tools": ["colgar"],
    "max_duration_s": 300,
    "speaking_rate": 1.0,
    "capture_fields": [{"key": "dir", "label": "Dirección", "description": "d", "required": True}],
    "analysis_fields": [
        {"key": "ok", "label": "OK", "description": "", "type": "bool", "options": []}
    ],
    "template_id": None,
    "purpose": "confirmacion",
    "created_at": "z",
    "updated_at": "z",
    "campo_nuevo": 9,
}
CAMPAIGN = {
    "id": "ca1",
    "agent_id": "ag1",
    "name": "Dic",
    "status": "draft",
    "retry_delays_s": [60],
}
CALL = {"id": "c1", "kind": "real", "status": "queued", "channel": "phone", "agent_name": "A"}


def test_data_declaration(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{CALLS}/data-declaration", {"version": "2026-10", "text": "Declaro que…"})
    d = client.calls.data_declaration()
    assert (d.version, d.text) == ("2026-10", "Declaro que…")


def test_referencia(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{CALLS}/templates", {"templates": [{"id": "t", "title": "T"}]})
    api.get(
        f"{CALLS}/countries",
        {
            "countries": [
                {
                    "code": "CO",
                    "name": "Colombia",
                    "dial_prefix": "57",
                    "price_per_min_usd": "0.0450",
                }
            ]
        },
    )
    api.get(
        f"{CALLS}/workspaces",
        {
            "workspaces": [
                {
                    "id": WS,
                    "name": "Tienda",
                    "status": "active",
                    "active": True,
                    "caller_id": None,
                    "created_at": "z",
                    "country": {"code": "CO", "name": "Colombia", "dial_prefix": "57"},
                    "recording_enabled": False,
                    "agent_count": 2,
                    "call_count": 10,
                }
            ]
        },
    )
    assert client.calls.templates.list()[0].title == "T"
    assert client.calls.countries.list()[0].price_per_min_usd == "0.0450"
    (ws,) = client.calls.workspaces.list()
    assert isinstance(ws, CallsWorkspaceSummary)
    assert ws.agent_count == 2 and ws.country.dial_prefix == "57" and ws.caller_id is None


def test_workspace_get_y_lecturas_del_espacio(api: FakeApi, client: VoceaClient) -> None:
    api.get(W, {"id": WS, "name": "T", "country": {"code": "CO"}})
    api.get(f"{W}/voices", {"voices": [{"id": "v", "kind": "own", "name": "Mi voz"}]})
    api.get(
        f"{W}/metrics",
        {
            "from": "2026-12-01",
            "to": "2026-12-20",
            "tz": "UTC",
            "totals": {"calls": 3},
            "by_day": [],
        },
    )
    api.get(
        f"{W}/caller-ids",
        {
            "numbers": [{"id": "n1", "e164": "+57300"}],
            "workspace_caller_id": None,
            "scheduling": {},
        },
    )
    api.get(
        f"{W}/call-schedule",
        {"schedule": None, "timezone": "America/Bogota", "schedule_open_now": True},
    )
    assert client.calls.workspaces.get(WS).id == WS
    assert client.calls.voices.list(WS)[0].kind == "own"
    m = client.calls.metrics.get(WS)
    assert api.api_requests[-1].url.query == b""
    client.calls.metrics.get(WS, from_="2026-12-01", to="2026-12-20", tz="UTC")
    assert query_of(api.api_requests[-1]) == {"from": "2026-12-01", "to": "2026-12-20", "tz": "UTC"}
    assert isinstance(m, CallsMetrics) and m.from_ == "2026-12-01" and m.totals == {"calls": 3}
    assert client.calls.caller_ids.get(WS).numbers[0].e164 == "+57300"
    sched = client.calls.schedule.get(WS)
    assert sched.schedule is None and sched.schedule_open_now is True


def test_workspace_id_inventado_se_escapa(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{CALLS}/workspaces/..%2Fadmin/agents", {"agents": []})
    assert client.calls.agents.list("../admin") == []


# -- agentes ----------------------------------------------------------------


def test_agents_list_get(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{W}/agents", {"agents": [AGENT]})
    api.get(f"{W}/agents/ag1", AGENT)
    (a,) = client.calls.agents.list(WS)
    assert isinstance(a, CallsAgent) and a.capture_fields[0].required is True
    assert a.analysis_fields[0].type == "bool" and a.prompt is None
    assert client.calls.agents.get(WS, "ag1").raw["campo_nuevo"] == 9


def test_agents_create_solo_envia_lo_pedido(api: FakeApi, client: VoceaClient) -> None:
    api.post(
        f"{W}/agents",
        httpx.Response(201, json={**AGENT, "prompt": "Hola", "sample_variables": {"a": "b"}}),
    )
    a = client.calls.agents.create(
        WS,
        name="Cobranza",
        voice_id="v1",
        prompt="Hola",
        tools=["colgar"],
        max_duration_s=60,
        backup_voice_id=None,
    )
    assert body_of(api.last("POST", f"{W}/agents")) == {
        "name": "Cobranza",
        "prompt": "Hola",
        "voice_id": "v1",
        "backup_voice_id": None,
        "tools": ["colgar"],
        "max_duration_s": 60,
    }
    assert a.prompt == "Hola" and a.sample_variables == {"a": "b"}
    client.calls.agents.create(WS, name="x", voice_id="v")
    assert body_of(api.api_requests[-1]) == {"name": "x", "voice_id": "v"}


def test_agents_replace_y_delete(api: FakeApi, client: VoceaClient) -> None:
    api.route("PUT", f"{W}/agents/ag1", AGENT)
    api.route("DELETE", f"{W}/agents/ag1", httpx.Response(204))
    client.calls.agents.replace(
        WS, "ag1", name="N", voice_id="v", template_id=None, speaking_rate=1.2
    )
    assert body_of(api.last("PUT", f"{W}/agents/ag1")) == {
        "name": "N",
        "voice_id": "v",
        "template_id": None,
        "speaking_rate": 1.2,
    }
    assert client.calls.agents.delete(WS, "ag1") is None


def test_el_cuerpo_nunca_lleva_variable_settings(api: FakeApi, client: VoceaClient) -> None:
    import inspect

    from vocea_sdk.calls.reference import AgentsResource

    assert "variable_settings" not in inspect.signature(AgentsResource.create).parameters
    assert UNSET is not None and not UNSET


# -- llamadas -----------------------------------------------------------------


def test_calls_list_get(api: FakeApi, client: VoceaClient) -> None:
    call = {
        "id": "c1",
        "agent_id": "ag1",
        "agent_name": "A",
        "status": "ended",
        "to_masked": "+57•••1122",
        "charge": "0.45",
        "created_by": {"user_id": "u", "email": "a@b.co"},
        "has_recording": True,
    }
    api.get(f"{W}/calls", {"calls": [call], "total": 1, "limit": 25, "offset": 0})
    api.get(
        f"{W}/calls/c1",
        {
            "id": "c1",
            "recording": {"status": "ready", "duration_ms": 1000},
            "created_by": {"user_id": "u", "email": "e"},
            "turns": [1],
        },
    )
    page = client.calls.calls.list(WS, limit=25, offset=0)
    assert query_of(api.api_requests[-1]) == {"limit": "25", "offset": "0"}
    assert page.calls[0].charge == "0.45" and page.calls[0].created_by.email == "a@b.co"
    detail = client.calls.calls.get(WS, "c1")
    assert detail.recording.status == "ready" and detail.turns == [1]
    assert detail.variables is None


def test_calls_create_cuerpo_y_authorized_no_se_rellena(api: FakeApi, client: VoceaClient) -> None:
    api.post(f"{W}/calls", httpx.Response(201, json=CALL))
    out = client.calls.calls.create(
        WS,
        agent_id="ag1",
        to="+573001112233",
        authorized=True,
        from_number_id=None,
        variables={"nombre": "Ana"},
        schedule={"local_date": "2026-12-30", "local_time": "10:00"},
        idempotency_key="k-1",
    )
    req = api.last("POST", f"{W}/calls")
    assert body_of(req) == {
        "agent_id": "ag1",
        "to": "+573001112233",
        "authorized": True,
        "from_number_id": None,
        "variables": {"nombre": "Ana"},
        "schedule": {"local_date": "2026-12-30", "local_time": "10:00"},
    }
    assert req.headers["idempotency-key"] == "k-1"
    assert isinstance(out, CallsCallCreated) and out.replayed is False and out.id == "c1"
    client.calls.calls.create(WS, agent_id="a", to="+57", authorized=False)
    assert body_of(api.api_requests[-1]) == {"agent_id": "a", "to": "+57", "authorized": False}
    # sin clave dada: se genera una UUID v4
    key = api.api_requests[-1].headers["idempotency-key"]
    assert len(key) == 36 and key[14] == "4"


def test_calls_cancel_y_recording(api: FakeApi, client: VoceaClient) -> None:
    api.post(f"{W}/calls/c1/cancel", CALL)
    api.get(f"{W}/calls/c1/recording", {"url": "https://signed", "expires_at": "z"})
    assert client.calls.calls.cancel(WS, "c1").status == "queued"
    assert "idempotency-key" not in api.api_requests[-1].headers
    link = client.calls.calls.get_recording(WS, "c1")
    assert api.api_requests[-1].url.query == b""
    client.calls.calls.get_recording(WS, "c1", download=True)
    assert query_of(api.api_requests[-1]) == {"download": "1"}
    assert link.url == "https://signed"


# -- campañas --------------------------------------------------------------------


def test_campaigns_crud_y_acciones(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{W}/campaigns", {"campaigns": [CAMPAIGN], "next_cursor": None})
    api.get(f"{W}/campaigns/ca1", {**CAMPAIGN, "progress": {"done": 0}})
    api.post(f"{W}/campaigns", httpx.Response(201, json=CAMPAIGN))
    api.route("PATCH", f"{W}/campaigns/ca1", CAMPAIGN)
    api.route("DELETE", f"{W}/campaigns/ca1", httpx.Response(204))
    for action in ("start", "pause", "resume", "cancel"):
        api.post(f"{W}/campaigns/ca1/{action}", {**CAMPAIGN, "status": action})
    api.get(f"{W}/campaigns/ca1/progress", {"orders": {"total": 0}, "outcomes": {}, "calls": {}})
    assert client.calls.campaigns.list(WS, status="running", limit=10).campaigns[0].name == "Dic"
    assert query_of(api.api_requests[-1]) == {"status": "running", "limit": "10"}
    assert client.calls.campaigns.get(WS, "ca1").progress == {"done": 0}
    client.calls.campaigns.create(
        WS, name="Dic", agent_id="ag1", window_days=[1, 2, 3], schedule=None
    )
    assert body_of(api.last("POST", f"{W}/campaigns")) == {
        "name": "Dic",
        "agent_id": "ag1",
        "window_days": [1, 2, 3],
        "schedule": None,
    }
    client.calls.campaigns.update(WS, "ca1", max_concurrency=5)
    assert body_of(api.last("PATCH", f"{W}/campaigns/ca1")) == {"max_concurrency": 5}
    client.calls.campaigns.update(WS, "ca1", schedule=None)
    assert body_of(api.last("PATCH", f"{W}/campaigns/ca1")) == {"schedule": None}
    assert client.calls.campaigns.delete(WS, "ca1") is None
    client.calls.campaigns.start(WS, "ca1")
    assert api.last("POST", f"{W}/campaigns/ca1/start").content == b""
    client.calls.campaigns.start(WS, "ca1", start_at="2026-12-25T10:00:00Z")
    assert body_of(api.last("POST", f"{W}/campaigns/ca1/start")) == {
        "start_at": "2026-12-25T10:00:00Z"
    }
    assert client.calls.campaigns.pause(WS, "ca1").status == "pause"
    assert client.calls.campaigns.resume(WS, "ca1").status == "resume"
    assert client.calls.campaigns.cancel(WS, "ca1").status == "cancel"
    assert client.calls.campaigns.progress(WS, "ca1").orders == {"total": 0}


# -- pedidos -----------------------------------------------------------------------


ORDERS_OK = {
    "results": [{"external_id": "A1", "order_id": "o1", "result": "created", "status": "pending"}],
    "summary": {"created": 1, "duplicate": 0, "corrected": 0, "invalid_phone": 0, "suppressed": 0},
    "replayed": False,
}


def test_orders_create_exige_declaracion_y_mantiene_la_clave(
    api: FakeApi, client: VoceaClient
) -> None:
    url = f"{W}/campaigns/ca1/orders"
    from tests.conftest import Seq

    api.post(
        url,
        Seq(
            error(503, {"error": {"code": "platform_unavailable", "message": "x"}}),
            error(200, ORDERS_OK, {"Idempotency-Replayed": "true"}),
        ),
    )
    out = client.calls.orders.create(
        WS,
        "ca1",
        orders=[{"external_id": "A1", "phone": "3001112233", "variables": {"n": "Ana"}}],
        data_declaration={"accepted": True, "version": "2026-10"},
        idempotency_key="lote-1",
    )
    reqs = api.to("POST", url)
    assert len(reqs) == 2
    assert {r.headers["idempotency-key"] for r in reqs} == {"lote-1"}
    assert body_of(reqs[0]) == {
        "orders": [{"external_id": "A1", "phone": "3001112233", "variables": {"n": "Ana"}}],
        "data_declaration": {"accepted": True, "version": "2026-10"},
    }
    assert isinstance(out, CallsCreateOrdersResult)
    assert out.replayed is True and out.idempotency_key == "lote-1"
    assert out.results[0].result == "created" and out.summary.created == 1


def test_orders_create_replayed_del_cuerpo(api: FakeApi, client: VoceaClient) -> None:
    url = f"{W}/campaigns/ca1/orders"
    api.post(url, {**ORDERS_OK, "replayed": True})
    out = client.calls.orders.create(
        WS, "ca1", orders=[], data_declaration={"accepted": True, "version": "v"}
    )
    assert out.replayed is True and len(out.idempotency_key or "") == 36


def test_orders_list_get(api: FakeApi, client: VoceaClient) -> None:
    order = {
        "id": "o1",
        "external_id": "A1",
        "phone_masked": "300•••",
        "status": "pending",
        "attempts_done": 0,
    }
    api.get(f"{W}/campaigns/ca1/orders", {"orders": [order], "next_cursor": "c2"})
    api.get(
        f"{W}/campaigns/ca1/orders/o1",
        {
            **order,
            "tech_retries": 0,
            "max_attempts": 3,
            "campaign_id": "ca1",
            "attempts": [],
            "variables": {"a": "b"},
        },
    )
    page = client.calls.orders.list(
        WS, "ca1", status="pending", outcome="x", q="A1", cursor="c1", limit=5
    )
    assert query_of(api.api_requests[-1]) == {
        "status": "pending",
        "outcome": "x",
        "q": "A1",
        "cursor": "c1",
        "limit": "5",
    }
    assert page.next_cursor == "c2" and page.orders[0].phone_masked == "300•••"
    detail = client.calls.orders.get(WS, "ca1", "o1")
    assert detail.max_attempts == 3 and detail.variables == {"a": "b"} and detail.notes is None


# -- importaciones --------------------------------------------------------------------


def test_imports_create_multipart(api: FakeApi, client: VoceaClient) -> None:
    imp = {
        "id": "b1",
        "campaign_id": "ca1",
        "status": "queued",
        "file_name": "p.csv",
        "size_bytes": 12,
        "total_rows": 0,
    }
    api.post(f"{W}/campaigns/ca1/import", httpx.Response(202, json=imp))
    out = client.calls.imports.create(
        WS,
        "ca1",
        file=b"telefono\n300\n",
        mapping={"phone": "telefono", "variables": {"n": "nombre"}},
        data_declaration={"accepted": True, "version": "v1"},
    )
    parts = multipart_parts(api.last("POST", f"{W}/campaigns/ca1/import"))
    by_name = {p[0]: p for p in parts}
    assert by_name["file"][1:] == ("import.csv", b"telefono\n300\n")
    assert json.loads(by_name["mapping"][2]) == {"phone": "telefono", "variables": {"n": "nombre"}}
    assert json.loads(by_name["data_declaration"][2]) == {"accepted": True, "version": "v1"}
    assert isinstance(out, CallsImport) and out.status == "queued"
    # sin Idempotency-Key
    assert "idempotency-key" not in api.api_requests[-1].headers


def test_imports_create_sin_mapping_y_no_se_reintenta(api: FakeApi, client: VoceaClient) -> None:
    api.post(
        f"{W}/campaigns/ca1/import",
        error(503, {"error": {"code": "platform_unavailable", "message": "x"}}),
    )
    from vocea_sdk import ServiceUnavailableError

    with pytest.raises(ServiceUnavailableError):
        client.calls.imports.create(
            WS, "ca1", file=("x.csv", b"a"), data_declaration={"accepted": True, "version": "v"}
        )
    assert "mapping" not in [p[0] for p in multipart_parts(api.api_requests[-1])]
    assert len(api.to("POST", f"{W}/campaigns/ca1/import")) == 1


def test_imports_list_get(api: FakeApi, client: VoceaClient) -> None:
    imp = {"id": "b1", "status": "done", "created_rows": 5}
    api.get(f"{W}/campaigns/ca1/import", {"imports": [imp]})
    api.get(f"{W}/campaigns/ca1/import/b1", imp)
    assert client.calls.imports.list(WS, "ca1", limit=3)[0].created_rows == 5
    assert query_of(api.api_requests[-1]) == {"limit": "3"}
    assert client.calls.imports.get(WS, "ca1", "b1").status == "done"


# -- rellamadas ------------------------------------------------------------------------


CB = {
    "id": "cb1",
    "phone_masked": "300•••",
    "local_date": "2026-12-30",
    "local_time": "10:00",
    "status": "scheduled",
    "can_cancel": True,
}


def test_callbacks(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{W}/callbacks", {"items": [CB], "next_cursor": None, "technical_hold": {"on": False}})
    api.get(f"{W}/callbacks/cb1", CB)
    api.post(f"{W}/callbacks", httpx.Response(201, json=CB))
    api.route("PATCH", f"{W}/callbacks/cb1", CB)
    api.post(f"{W}/callbacks/cb1/cancel", {**CB, "status": "cancelled"})
    api.get(
        f"{W}/pending-by-schedule",
        {"now": "z", "timezone": "UTC", "total": 1, "groups": [{"a": 1}]},
    )
    page = client.calls.callbacks.list(
        WS,
        from_="2026-12-01",
        to="2026-12-31",
        status=["scheduled", "dialing"],
        purpose="p",
        campaign_id="ca1",
        created_by="u",
        cursor="c",
        limit=10,
    )
    assert query_of(api.api_requests[-1]) == {
        "from": "2026-12-01",
        "to": "2026-12-31",
        "status": "scheduled,dialing",
        "purpose": "p",
        "campaign_id": "ca1",
        "created_by": "u",
        "cursor": "c",
        "limit": "10",
    }
    assert page.items[0].can_cancel is True and page.technical_hold == {"on": False}
    assert client.calls.callbacks.get(WS, "cb1").local_time == "10:00"
    client.calls.callbacks.create(
        WS, origin_call_id="c1", local_date="2026-12-30", local_time="10:00", note="nota"
    )
    assert body_of(api.last("POST", f"{W}/callbacks")) == {
        "origin_call_id": "c1",
        "local_date": "2026-12-30",
        "local_time": "10:00",
        "note": "nota",
    }
    client.calls.callbacks.create(WS, origin_call_id="c1", local_date="d", local_time="t")
    assert "note" not in body_of(api.api_requests[-1])
    client.calls.callbacks.reschedule(WS, "cb1", local_date="2026-12-31", local_time="11:00")
    assert body_of(api.last("PATCH", f"{W}/callbacks/cb1")) == {
        "local_date": "2026-12-31",
        "local_time": "11:00",
    }
    assert client.calls.callbacks.cancel(WS, "cb1", reason="handled").status == "cancelled"
    assert body_of(api.last("POST", f"{W}/callbacks/cb1/cancel")) == {"reason": "handled"}
    client.calls.callbacks.cancel(WS, "cb1")
    assert api.last("POST", f"{W}/callbacks/cb1/cancel").content == b""
    pending = client.calls.callbacks.pending_by_schedule(WS)
    assert pending.groups == [{"a": 1}]


def test_notes(api: FakeApi, client: VoceaClient) -> None:
    note = {"id": "n1", "call_id": "c1", "reason": "x", "status": "pending", "can_close": False}
    api.get(f"{W}/notes", {"items": [note], "next_cursor": None, "pending_count": 4})
    api.get(f"{W}/notes/n1", note)
    page = client.calls.notes.list(
        WS, status="pending", reason="r", campaign_id="ca1", cursor="c", limit=7
    )
    assert query_of(api.api_requests[-1]) == {
        "status": "pending",
        "reason": "r",
        "campaign_id": "ca1",
        "cursor": "c",
        "limit": "7",
    }
    assert page.pending_count == 4 and page.items[0].call_id == "c1"
    assert client.calls.notes.get(WS, "n1").status == "pending"
