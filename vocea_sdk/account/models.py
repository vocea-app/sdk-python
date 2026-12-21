"""Modelos de la cuenta (snake_case en el cable). Los importes son cadenas
decimales tal como las manda la API."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .._models import Model


@dataclass
class AccountOrganizationRef(Model):
    id: str
    name: str
    role: str  # owner | admin | billing | member
    entitlements: list[str]


@dataclass
class AccountTerms(Model):
    accepted_version: str | None
    accepted_at: str | None
    current_version: str | None
    acceptance_required: bool


@dataclass
class AccountMe(Model):
    id: str
    email: str
    full_name: str | None
    role: str
    preferred_language: str | None
    preferred_theme: str | None
    email_verified: bool
    organizations: list[AccountOrganizationRef]
    needs_organization: bool
    active_organization_id: str | None
    affiliate_code: str | None
    created_at: str
    terms: AccountTerms

    _nested = {
        "organizations": (AccountOrganizationRef, True),
        "terms": (AccountTerms, False),
    }


@dataclass
class AccountWallet(Model):
    organization_id: str
    available_usd: str  # puede ser negativo
    held_usd: str
    currency: str
    status: str  # ok | low | empty
    active_holds: int
    next_poll_at: str | None


@dataclass
class AccountTransaction(Model):
    id: str
    type: str
    amount_usd: str  # con signo
    balance_after_usd: str
    product: str
    description_key: str
    description_params: dict[str, Any] | None
    reference_type: str | None
    reference_id: str | None
    actor_type: str
    actor_user_id: str | None
    actor_name: str | None
    workspace_id: str | None
    workspace_name: str | None
    created_at: str


@dataclass
class AccountTransactionPage(Model):
    items: list[AccountTransaction]
    page: int
    page_size: int
    total: int

    _nested = {"items": (AccountTransaction, True)}


@dataclass
class AccountHold(Model):
    id: str
    product: str
    amount_usd: str
    status: str
    reference_type: str | None
    expires_at: str
    created_at: str


@dataclass
class AccountWalletWorkspace(Model):
    product: str
    workspace_id: str
    name: str | None


@dataclass
class AccountPackage(Model):
    id: str
    name: str
    price_usd: str


@dataclass
class AccountCheckout(Model):
    checkout_id: str
    checkout_url: str
