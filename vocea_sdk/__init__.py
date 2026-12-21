"""SDK oficial de Vocea para Python (1.0).

from vocea_sdk import VoceaClient

with VoceaClient() as vocea:      # lee VOCEA_API_KEY
    audio = vocea.speech.audios.generate(
        provider_voice_id="...", text="Hola", language_code="es"
    )
"""

from __future__ import annotations

from . import calls, speech, webhooks
from ._client import VoceaClient
from ._discovery import DiscoveryAccount, DiscoveryDocument, DiscoveryProduct
from ._unset import UNSET
from ._upload import Upload
from ._version import __version__
from .account import (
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
from .calls import *  # noqa: F401,F403
from .errors import (
    ApiKeyNotAllowedError,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    InsufficientScopeError,
    NotFoundError,
    PaymentRequiredError,
    PermissionDeniedError,
    ProductNotEntitledError,
    RateLimitError,
    ServerError,
    ServiceUnavailableError,
    VoceaAPIError,
    VoceaConfigError,
    VoceaConnectionError,
    VoceaDiscoveryError,
    VoceaError,
    VoceaProductUnavailableError,
    VoceaTimeoutError,
    VoceaWebhookVerificationError,
)
from .scopes import Scopes
from .speech import *  # noqa: F401,F403
from .webhooks import CallsWebhookEvent

VERSION = __version__

__all__ = [
    "VERSION",
    "VoceaClient",
    "__version__",
    "UNSET",
    "Upload",
    "Scopes",
    "webhooks",
    "calls",
    "speech",
    "CallsWebhookEvent",
    "DiscoveryAccount",
    "DiscoveryDocument",
    "DiscoveryProduct",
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
    # errores
    "VoceaError",
    "VoceaConfigError",
    "VoceaDiscoveryError",
    "VoceaProductUnavailableError",
    "VoceaConnectionError",
    "VoceaTimeoutError",
    "VoceaWebhookVerificationError",
    "VoceaAPIError",
    "BadRequestError",
    "AuthenticationError",
    "PaymentRequiredError",
    "PermissionDeniedError",
    "InsufficientScopeError",
    "ApiKeyNotAllowedError",
    "ProductNotEntitledError",
    "NotFoundError",
    "ConflictError",
    "RateLimitError",
    "ServerError",
    "ServiceUnavailableError",
]
__all__ += calls.__all__
__all__ += speech.__all__
