from __future__ import annotations

from typing import Any

import pytest
from vocea_sdk import (
    AccountCheckout,
    AccountHold,
    AccountMe,
    AccountPackage,
    AccountTransactionPage,
    AccountWallet,
    AccountWalletWorkspace,
    VoceaClient,
)

from tests.conftest import ACCOUNT_API, FakeApi, Seq, body_of, query_of

ORG = "11111111-1111-1111-1111-111111111111"
ME: dict[str, Any] = {
    "id": "u1",
    "email": "a@b.co",
    "full_name": "Ana",
    "role": "user",
    "preferred_language": "es",
    "preferred_theme": None,
    "email_verified": True,
    "organizations": [{"id": ORG, "name": "Acme", "role": "owner", "entitlements": ["speech"]}],
    "needs_organization": False,
    "active_organization_id": ORG,
    "affiliate_code": None,
    "created_at": "2026-01-01T00:00:00.000Z",
    "terms": {
        "accepted_version": "1",
        "accepted_at": "2026-01-01T00:00:00.000Z",
        "current_version": "1",
        "acceptance_required": False,
    },
    "campo_nuevo": 1,
}
TX = {
    "id": "t1",
    "type": "consumption",
    "amount_usd": "-0.45000000",
    "balance_after_usd": "9.55",
    "product": "speech",
    "description_key": "speech.audio",
    "description_params": {"chars": 10},
    "reference_type": None,
    "reference_id": None,
    "actor_type": "api_key",
    "actor_user_id": None,
    "actor_name": None,
    "workspace_id": None,
    "workspace_name": None,
    "created_at": "2026-12-01T00:00:00.000Z",
}


def test_me(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{ACCOUNT_API}/me", ME)
    me = client.account.me()
    assert isinstance(me, AccountMe)
    assert me.email == "a@b.co" and me.needs_organization is False
    assert me.organizations[0].role == "owner"
    assert me.terms.current_version == "1"
    assert me.raw["campo_nuevo"] == 1
    assert not hasattr(me, "campo_nuevo")


def test_organization_id_se_lee_una_vez(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{ACCOUNT_API}/me", ME)
    assert client.account.organization_id() == ORG
    assert client.account.organization_id() == ORG
    assert len(api.to("GET", f"{ACCOUNT_API}/me")) == 1


def test_wallet_get_usa_la_organizacion_de_la_clave(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{ACCOUNT_API}/me", ME)
    wallet = {
        "organization_id": ORG,
        "available_usd": "-1.50",
        "held_usd": "0.10",
        "currency": "USD",
        "status": "low",
        "active_holds": 2,
        "next_poll_at": None,
    }
    api.get(f"{ACCOUNT_API}/organizations/{ORG}/wallet", wallet)
    w = client.account.wallet.get()
    assert isinstance(w, AccountWallet)
    assert w.available_usd == "-1.50" and isinstance(w.available_usd, str)
    assert w.active_holds == 2 and w.next_poll_at is None


def test_wallet_get_con_organizacion_explicita_no_pide_me(
    api: FakeApi, client: VoceaClient
) -> None:
    api.get(f"{ACCOUNT_API}/organizations/otra/wallet", {"organization_id": "otra"})
    client.account.wallet.get("otra")
    assert api.to("GET", f"{ACCOUNT_API}/me") == []


def test_list_transactions_query_solo_con_lo_dado(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{ACCOUNT_API}/organizations/{ORG}/wallet/transactions",
        {"items": [TX], "page": 1, "page_size": 5, "total": 1},
    )
    client.account.wallet.list_transactions(ORG)
    assert query_of(api.api_requests[-1]) == {}
    page = client.account.wallet.list_transactions(
        ORG, page=2, page_size=5, type="consumption", product="speech", workspace_id="w"
    )
    assert query_of(api.api_requests[-1]) == {
        "page": "2",
        "page_size": "5",
        "type": "consumption",
        "product": "speech",
        "workspace_id": "w",
    }
    assert isinstance(page, AccountTransactionPage)
    assert page.items[0].amount_usd == "-0.45000000"
    assert page.items[0].description_params == {"chars": 10}


def test_list_transactions_all_recorre_paginas(api: FakeApi, client: VoceaClient) -> None:
    def tx(i: int) -> dict[str, Any]:
        return {**TX, "id": f"t{i}"}

    pages = {
        "1": {"items": [tx(1), tx(2)], "page": 1, "page_size": 2, "total": 5},
        "2": {"items": [tx(3), tx(4)], "page": 2, "page_size": 2, "total": 5},
        "3": {"items": [tx(5)], "page": 3, "page_size": 2, "total": 5},
    }
    api.get(
        f"{ACCOUNT_API}/organizations/{ORG}/wallet/transactions",
        lambda r: pages[r.url.params["page"]],
    )
    ids = [t.id for t in client.account.wallet.list_transactions_all(ORG, page_size=2)]
    assert ids == ["t1", "t2", "t3", "t4", "t5"]
    assert len(api.api_requests) == 3


def test_list_holds_y_workspaces_desenvuelven_items(api: FakeApi, client: VoceaClient) -> None:
    hold = {
        "id": "h1",
        "product": "calls",
        "amount_usd": "1.00",
        "status": "active",
        "reference_type": "call",
        "expires_at": "x",
        "created_at": "y",
    }
    api.get(f"{ACCOUNT_API}/organizations/{ORG}/wallet/holds", {"items": [hold]})
    api.get(
        f"{ACCOUNT_API}/organizations/{ORG}/wallet/workspaces",
        {"items": [{"product": "calls", "workspace_id": "w1", "name": None}]},
    )
    holds = client.account.wallet.list_holds(ORG, status="settled")
    assert query_of(api.api_requests[-1]) == {"status": "settled"}
    assert isinstance(holds[0], AccountHold) and holds[0].amount_usd == "1.00"
    ws = client.account.wallet.list_workspaces(ORG)
    assert isinstance(ws[0], AccountWalletWorkspace) and ws[0].name is None


def test_list_packages(api: FakeApi, client: VoceaClient) -> None:
    api.get(
        f"{ACCOUNT_API}/billing/packages",
        {"items": [{"id": "p1", "name": "10", "price_usd": "10.00"}]},
    )
    (pkg,) = client.account.billing.list_packages()
    assert isinstance(pkg, AccountPackage) and pkg.price_usd == "10.00"
    assert "authorization" in api.api_requests[0].headers


def test_create_checkout(api: FakeApi, client: VoceaClient) -> None:
    url = f"{ACCOUNT_API}/organizations/{ORG}/billing/checkout"
    api.post(
        url,
        __import__("httpx").Response(
            201, json={"checkout_id": "c1", "checkout_url": "https://pay"}
        ),
    )
    out = client.account.billing.create_checkout("p1", organization_id=ORG)
    assert isinstance(out, AccountCheckout) and out.checkout_url == "https://pay"
    assert body_of(api.last("POST", url)) == {"package_id": "p1"}
    client.account.billing.create_checkout("p1", organization_id=ORG, success_url="https://ok")
    assert body_of(api.last("POST", url)) == {"package_id": "p1", "success_url": "https://ok"}


def test_el_id_de_organizacion_se_escapa(api: FakeApi, client: VoceaClient) -> None:
    api.get(f"{ACCOUNT_API}/organizations/a%2Fb/wallet", {})
    client.account.wallet.get("a/b")


def test_organization_id_sin_organizacion_activa(api: FakeApi, client: VoceaClient) -> None:
    from vocea_sdk import VoceaError

    api.get(f"{ACCOUNT_API}/me", Seq({**ME, "active_organization_id": None}))
    with pytest.raises(VoceaError):
        client.account.organization_id()
