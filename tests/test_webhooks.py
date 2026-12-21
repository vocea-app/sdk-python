from __future__ import annotations

import pytest
from vocea_sdk import CallsWebhookEvent, VoceaWebhookVerificationError, webhooks
from vocea_sdk.webhooks import verify

SECRET = "whsec_0123456789abcdef0123456789abcdef"
TS = "1700000000"
BODY = (
    '{"id":"3f2b8c1e-5d4a-4b7e-9c1d-0a1b2c3d4e5f","type":"call.ended",'
    '"created_at":"2026-10-28T15:04:05Z","workspace_id":"9a8b7c6d-1e2f-4a3b-8c4d-5e6f7a8b9c0d",'
    '"data":{"call_id":"c1"}}'
)
SIG = "17ec65a4986c477cbfeacb6c6151daea6f1c37dc6d2b3deefa2bb9d54cc0d1e0"
SIG_OTHER_SECRET = "26f4ca97985af740818a1d9dc02e4e65911402e1414197ac5c1eca6180169e15"
SIG_OTHER_TS = "6d16d85cbe23598141087804764f4db54f98a329fe4894111e0e9c752f2b488b"
OTHER_SECRET = "whsec_ffffffffffffffffffffffffffffffff"


def headers(sig: str, ts: str = TS) -> dict[str, str]:
    return {"X-Vocea-Timestamp": ts, "X-Vocea-Signature": sig}


def test_firma_valida() -> None:
    event = verify(BODY, headers(f"v1={SIG}"), SECRET, now=1700000000)
    assert isinstance(event, CallsWebhookEvent)
    assert event.type == "call.ended"
    assert event.id == "3f2b8c1e-5d4a-4b7e-9c1d-0a1b2c3d4e5f"
    assert event.workspace_id == "9a8b7c6d-1e2f-4a3b-8c4d-5e6f7a8b9c0d"
    assert event.created_at == "2026-10-28T15:04:05Z"
    assert event.data == {"call_id": "c1"}
    assert event.raw["type"] == "call.ended"


def test_acepta_bytes_y_cabeceras_en_minusculas() -> None:
    event = verify(
        BODY.encode(),
        {"x-vocea-timestamp": TS, "x-vocea-signature": f"v1={SIG}"},
        SECRET,
        now=1700000000,
    )
    assert event.type == "call.ended"


def test_vectores_de_otros_secretos_y_marcas() -> None:
    # Los valores de la prosa de docs/WEBHOOKS.md (6a737ab5…, 00355f40…) son de
    # cuando el campo era `store_id`; estos son los de sign_test.go en qa.

    verify(BODY, headers(f"v1={SIG_OTHER_SECRET}"), OTHER_SECRET, now=1700000000)
    verify(BODY, headers(f"v1={SIG_OTHER_TS}", "1700000001"), SECRET, now=1700000001)


def test_rotacion_con_dos_firmas() -> None:
    bad = "0" * 64
    verify(BODY, headers(f"v1={bad},v1={SIG}"), SECRET, now=1700000000)
    verify(BODY, headers(f"v1={SIG} , v1={bad}"), SECRET, now=1700000000)


def test_parte_v0_se_ignora() -> None:
    verify(BODY, headers(f"v0={'1' * 64},v1={SIG}"), SECRET, now=1700000000)
    with pytest.raises(VoceaWebhookVerificationError):
        verify(BODY, headers(f"v0={SIG}"), SECRET, now=1700000000)


def test_cuerpo_alterado() -> None:
    with pytest.raises(VoceaWebhookVerificationError, match="firma"):
        verify(BODY.replace("c1", "c2"), headers(f"v1={SIG}"), SECRET, now=1700000000)


def test_secreto_equivocado() -> None:
    with pytest.raises(VoceaWebhookVerificationError):
        verify(BODY, headers(f"v1={SIG}"), OTHER_SECRET, now=1700000000)


@pytest.mark.parametrize(
    ("now", "ok"),
    [(1700000300, True), (1700000301, False), (1699999700, True), (1699999699, False)],
)
def test_tolerancia(now: int, ok: bool) -> None:
    if ok:
        verify(BODY, headers(f"v1={SIG}"), SECRET, now=now)
    else:
        with pytest.raises(VoceaWebhookVerificationError, match="fuera de tolerancia"):
            verify(BODY, headers(f"v1={SIG}"), SECRET, now=now)


def test_tolerancia_configurable() -> None:
    verify(BODY, headers(f"v1={SIG}"), SECRET, now=1700000900, tolerance_seconds=1000)


def test_cabeceras_ausentes_o_malformadas() -> None:
    with pytest.raises(VoceaWebhookVerificationError):
        verify(BODY, {"X-Vocea-Signature": f"v1={SIG}"}, SECRET, now=1700000000)
    with pytest.raises(VoceaWebhookVerificationError):
        verify(BODY, {"X-Vocea-Timestamp": TS}, SECRET, now=1700000000)
    for bad_ts in ("abc", "17000000.5", "-1", "1" * 13, ""):
        with pytest.raises(VoceaWebhookVerificationError):
            verify(BODY, headers(f"v1={SIG}", bad_ts), SECRET, now=1700000000)


def test_hex_de_longitud_distinta_no_lanza_otra_excepcion() -> None:
    for sig in (f"v1={SIG[:-2]}", f"v1={SIG}00", "v1=", "v1=zz", "", "v1"):
        with pytest.raises(VoceaWebhookVerificationError):
            verify(BODY, headers(sig), SECRET, now=1700000000)


def test_mayusculas_en_el_hex_no_valen() -> None:
    with pytest.raises(VoceaWebhookVerificationError):
        verify(BODY, headers(f"v1={SIG.upper()}"), SECRET, now=1700000000)


def test_el_mensaje_no_incluye_el_secreto() -> None:
    with pytest.raises(VoceaWebhookVerificationError) as info:
        verify(BODY, headers("v1=" + "0" * 64), SECRET, now=1700000000)
    assert SECRET not in str(info.value)


def test_firma_valida_de_un_cuerpo_que_no_es_json() -> None:
    import hashlib
    import hmac

    body = b"no-json"
    sig = hmac.new(SECRET.encode(), TS.encode() + b"." + body, hashlib.sha256).hexdigest()
    with pytest.raises(VoceaWebhookVerificationError, match="JSON"):
        verify(body, headers(f"v1={sig}"), SECRET, now=1700000000)


def test_modulo_expuesto_en_el_paquete() -> None:
    assert webhooks.verify is verify
    assert "call.ended" in webhooks.EVENT_TYPES
