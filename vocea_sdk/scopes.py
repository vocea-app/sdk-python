"""Ámbitos de las claves de API (solo como ayuda: las claves se crean en la web
de la cuenta)."""

from __future__ import annotations

from typing import Final


class Scopes:
    ACCOUNT_WALLET_READ: Final = "account:wallet.read"
    ACCOUNT_BILLING_WRITE: Final = "account:billing.write"
    SPEECH_READ: Final = "speech:read"
    SPEECH_GENERATE: Final = "speech:generate"
    SPEECH_TRANSCRIBE: Final = "speech:transcribe"
    SPEECH_VOICES_WRITE: Final = "speech:voices.write"
    CALLS_READ: Final = "calls:read"
    CALLS_WRITE: Final = "calls:write"
    CALLS_RECORDINGS_READ: Final = "calls:recordings.read"
    CALLS_TRANSCRIPTS_READ: Final = "calls:transcripts.read"

    ALL: Final = (
        ACCOUNT_WALLET_READ,
        ACCOUNT_BILLING_WRITE,
        SPEECH_READ,
        SPEECH_GENERATE,
        SPEECH_TRANSCRIBE,
        SPEECH_VOICES_WRITE,
        CALLS_READ,
        CALLS_WRITE,
        CALLS_RECORDINGS_READ,
        CALLS_TRANSCRIPTS_READ,
    )
