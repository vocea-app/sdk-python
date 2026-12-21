from __future__ import annotations

from typing import Any, Callable
from urllib.parse import quote

from .._http import Transport
from .._models import model_list
from .models import AccountCheckout, AccountPackage


class BillingResource:
    """Paquetes de saldo y pago (Lemon Squeezy)."""

    def __init__(self, transport: Transport, organization_id: Callable[[], str]) -> None:
        self._t = transport
        self._org = organization_id

    def list_packages(self, *, timeout: float | None = None) -> list[AccountPackage]:
        data = self._t.request("account", "GET", "/billing/packages", timeout=timeout)
        return model_list(AccountPackage, data, "items")

    def create_checkout(
        self,
        package_id: str,
        *,
        success_url: str | None = None,
        organization_id: str | None = None,
        timeout: float | None = None,
    ) -> AccountCheckout:
        """Crea el pago de un paquete. No cobra: devuelve la URL que abre una
        persona. Exige `account:billing.write` y que quien creó la clave sea
        `owner` de la organización."""
        body: dict[str, Any] = {"package_id": package_id}
        if success_url is not None:
            body["success_url"] = success_url
        org = organization_id or self._org()
        data = self._t.request(
            "account",
            "POST",
            f"/organizations/{quote(org, safe='')}/billing/checkout",
            json=body,
            timeout=timeout,
        )
        return AccountCheckout.from_dict(data)
