"""Suite e2e contra QA. Solo a demanda, NUNCA en CI:

    VOCEA_API_KEY=vca_… VOCEA_ACCOUNT_URL=https://qa-account.vocea.app \\
        pytest e2e -m e2e

Variables (también se leen de un `.env` local, ignorado por git):

    VOCEA_API_KEY            clave de QA con los 10 ámbitos (obligatoria; sin ella se salta todo)
    VOCEA_ACCOUNT_URL        https://qa-account.vocea.app
    VOCEA_E2E_LIMITED_KEY    opcional: clave solo con speech:read
    VOCEA_E2E_WORKSPACE_ID   opcional: espacio de trabajo de Calls de esa organización
    VOCEA_E2E_SPEND=1        opcional: habilita lo que gasta saldo (mínimo)
    VOCEA_E2E_CALL_TO=+57…   opcional y aparte: una llamada real a ESE número
    VOCEA_E2E_CHECKOUT=1     opcional: crea un pago de prueba (clave de un owner)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator

import pytest
from vocea_sdk import VoceaClient


def _load_dotenv() -> None:
    path = Path(__file__).resolve().parent.parent / ".env"
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_dotenv()


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    for item in items:
        item.add_marker(pytest.mark.e2e)
        if not os.environ.get("VOCEA_API_KEY"):
            item.add_marker(pytest.mark.skip(reason="sin VOCEA_API_KEY: la suite e2e se salta"))


@pytest.fixture(scope="session")
def vocea() -> Iterator[VoceaClient]:
    with VoceaClient() as client:
        yield client


@pytest.fixture(scope="session")
def workspace_id() -> str:
    value = os.environ.get("VOCEA_E2E_WORKSPACE_ID")
    if not value:
        pytest.skip("sin VOCEA_E2E_WORKSPACE_ID")
    return value


@pytest.fixture(scope="session")
def spend() -> None:
    if os.environ.get("VOCEA_E2E_SPEND") != "1":
        pytest.skip("sin VOCEA_E2E_SPEND=1 (esta prueba gasta saldo)")


@pytest.fixture(scope="session")
def limited_key() -> str:
    value = os.environ.get("VOCEA_E2E_LIMITED_KEY")
    if not value:
        pytest.skip("sin VOCEA_E2E_LIMITED_KEY")
    return value
