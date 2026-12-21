from __future__ import annotations

import uuid
from typing import Iterator, Mapping, Sequence, TypedDict

from .._http import Transport
from .._pagination import paginate_cursor
from .models import CallsCreateOrdersResult, CallsOrder, CallsOrderDetail, CallsOrderPage
from .reference import q as _q
from .reference import ws_path


class _OrderInputRequired(TypedDict):
    external_id: str
    phone: str


class CallsOrderInput(_OrderInputRequired, total=False):
    """Un pedido de `orders.create`: `external_id` (≤128) y `phone`; `variables`
    opcional."""

    variables: dict[str, str]


class CallsDataDeclarationAcceptance(TypedDict):
    """`{"accepted": True, "version": <versión vigente de calls.data_declaration()>}`."""

    accepted: bool
    version: str


class OrdersResource:
    """Pedidos de una campaña (`calls:read`; crear pide `calls:write`)."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def create(
        self,
        workspace_id: str,
        campaign_id: str,
        *,
        orders: Sequence[CallsOrderInput | Mapping[str, object]],
        data_declaration: CallsDataDeclarationAcceptance | Mapping[str, object],
        idempotency_key: str | None = None,
        timeout: float | None = None,
    ) -> CallsCreateOrdersResult:
        """Carga de 1 a 500 pedidos (cuerpo ≤4 MiB).

        `data_declaration` es obligatorio y el SDK no lo rellena: la versión
        vigente sale de `calls.data_declaration()` y aceptarla es decisión de
        la persona. No llama a nadie mientras la campaña no esté en marcha.
        La `Idempotency-Key` (la tuya o un UUID v4) se mantiene en los
        reintentos y vuelve en `idempotency_key`.
        """
        key = idempotency_key or str(uuid.uuid4())
        data, headers = self._t.request_full(
            "calls",
            "POST",
            ws_path(workspace_id, f"/campaigns/{_q(campaign_id)}/orders"),
            json={"orders": list(orders), "data_declaration": dict(data_declaration)},
            idempotency_key=key,
            timeout=timeout,
        )
        result = CallsCreateOrdersResult.from_dict(data)
        result.idempotency_key = key
        result.replayed = bool(result.replayed) or (
            headers.get("idempotency-replayed", "").lower() == "true"
        )
        return result

    def list(
        self,
        workspace_id: str,
        campaign_id: str,
        *,
        status: str | None = None,
        outcome: str | None = None,
        q: str | None = None,
        cursor: str | None = None,
        limit: int | None = None,
        timeout: float | None = None,
    ) -> CallsOrderPage:
        data = self._t.request(
            "calls",
            "GET",
            ws_path(workspace_id, f"/campaigns/{_q(campaign_id)}/orders"),
            query={
                "status": status,
                "outcome": outcome,
                "q": q,
                "cursor": cursor,
                "limit": limit,
            },
            timeout=timeout,
        )
        return CallsOrderPage.from_dict(data)

    def list_all(
        self,
        workspace_id: str,
        campaign_id: str,
        *,
        status: str | None = None,
        outcome: str | None = None,
        q: str | None = None,
        limit: int = 200,
    ) -> Iterator[CallsOrder]:
        def fetch(cursor: str | None):  # type: ignore[no-untyped-def]
            p = self.list(
                workspace_id,
                campaign_id,
                status=status,
                outcome=outcome,
                q=q,
                cursor=cursor,
                limit=limit,
            )
            return p.orders, p.next_cursor

        return paginate_cursor(fetch)

    def get(
        self,
        workspace_id: str,
        campaign_id: str,
        order_id: str,
        *,
        timeout: float | None = None,
    ) -> CallsOrderDetail:
        data = self._t.request(
            "calls",
            "GET",
            ws_path(workspace_id, f"/campaigns/{_q(campaign_id)}/orders/{_q(order_id)}"),
            timeout=timeout,
        )
        return CallsOrderDetail.from_dict(data)
