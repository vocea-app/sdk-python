"""Espacio de nombres `account`: identidad de la clave, billetera y pagos."""

from __future__ import annotations

from .._http import Transport
from ..errors import VoceaError
from .billing import BillingResource
from .models import (
    AccountCheckout,
    AccountHold,
    AccountMe,
    AccountOrganizationRef,
    AccountPackage,
    AccountTerms,
    AccountTransaction,
    AccountTransactionPage,
    AccountWallet,
    AccountWalletWorkspace,
)
from .wallet import WalletResource

__all__ = [
    "Account",
    "AccountCheckout",
    "AccountHold",
    "AccountMe",
    "AccountOrganizationRef",
    "AccountPackage",
    "AccountTerms",
    "AccountTransaction",
    "AccountTransactionPage",
    "AccountWallet",
    "AccountWalletWorkspace",
]


class Account:
    """`vocea.account`: `me()`, `organization_id()`, `wallet` y `billing`."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport
        self._organization_id: str | None = None
        self.wallet = WalletResource(transport, self.organization_id)
        self.billing = BillingResource(transport, self.organization_id)

    def me(self, *, timeout: float | None = None) -> AccountMe:
        """`GET /me`. Con una clave, `organizations` trae solo la de la clave."""
        return AccountMe.from_dict(self._t.request("account", "GET", "/me", timeout=timeout))

    def organization_id(self) -> str:
        """Id de la organización de la clave (`active_organization_id`).

        Se lee una vez y se guarda: una clave nunca cambia de organización.
        """
        if self._organization_id is None:
            org = self.me().active_organization_id
            if not org:
                raise VoceaError("la clave no tiene una organización activa")
            self._organization_id = org
        return self._organization_id
