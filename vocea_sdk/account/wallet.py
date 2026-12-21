from __future__ import annotations

from typing import Callable, Iterator
from urllib.parse import quote

from .._http import Transport
from .._models import model_list
from .._pagination import paginate_numbered
from .models import (
    AccountHold,
    AccountTransaction,
    AccountTransactionPage,
    AccountWallet,
    AccountWalletWorkspace,
)

OrgResolver = Callable[[], str]


class WalletResource:
    """Saldo, movimientos y retenciones de la organización (`account:wallet.read`)."""

    def __init__(self, transport: Transport, organization_id: OrgResolver) -> None:
        self._t = transport
        self._org = organization_id

    def _path(self, organization_id: str | None, suffix: str) -> str:
        org = organization_id or self._org()
        return f"/organizations/{quote(org, safe='')}/wallet{suffix}"

    def get(
        self, organization_id: str | None = None, *, timeout: float | None = None
    ) -> AccountWallet:
        data = self._t.request("account", "GET", self._path(organization_id, ""), timeout=timeout)
        return AccountWallet.from_dict(data)

    def list_transactions(
        self,
        organization_id: str | None = None,
        *,
        page: int | None = None,
        page_size: int | None = None,
        type: str | None = None,
        product: str | None = None,
        workspace_id: str | None = None,
        timeout: float | None = None,
    ) -> AccountTransactionPage:
        data = self._t.request(
            "account",
            "GET",
            self._path(organization_id, "/transactions"),
            query={
                "page": page,
                "page_size": page_size,
                "type": type,
                "product": product,
                "workspace_id": workspace_id,
            },
            timeout=timeout,
        )
        return AccountTransactionPage.from_dict(data)

    def list_transactions_all(
        self,
        organization_id: str | None = None,
        *,
        page_size: int = 100,
        type: str | None = None,
        product: str | None = None,
        workspace_id: str | None = None,
    ) -> Iterator[AccountTransaction]:
        def fetch(page: int, size: int):  # type: ignore[no-untyped-def]
            p = self.list_transactions(
                organization_id,
                page=page,
                page_size=size,
                type=type,
                product=product,
                workspace_id=workspace_id,
            )
            return p.items, p.total, p.page_size

        return paginate_numbered(fetch, page_size)

    def list_holds(
        self,
        organization_id: str | None = None,
        *,
        status: str | None = None,
        timeout: float | None = None,
    ) -> list[AccountHold]:
        data = self._t.request(
            "account",
            "GET",
            self._path(organization_id, "/holds"),
            query={"status": status},
            timeout=timeout,
        )
        return model_list(AccountHold, data, "items")

    def list_workspaces(
        self, organization_id: str | None = None, *, timeout: float | None = None
    ) -> list[AccountWalletWorkspace]:
        data = self._t.request(
            "account", "GET", self._path(organization_id, "/workspaces"), timeout=timeout
        )
        return model_list(AccountWalletWorkspace, data, "items")
