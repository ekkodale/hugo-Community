"""Shared pytest configuration.

The application modules use flat imports (`from config import ...`,
`from tools.building import ...`) and rely on `src/` being on the import path.
Tests run from the project root, so we add `src/` to sys.path here rather than
restructuring the package.
"""

import sys
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Keep tests deterministic regardless of the developer's environment."""
    for var in (
        "MCP_AUTH_MODE",
        "MCP_API_KEY",
        "MCP_PUBLIC_URL",
        "MCP_TRUST_PROXY_HEADERS",
        "KEYCLOAK_URL",
        "KEYCLOAK_REALM",
        "KEYCLOAK_CLIENT_ID",
        "KEYCLOAK_AUDIENCE",
        "MCP_TOOLS",
        "MCP_TRANSPORT",
        "MCP_SERVER_NAME",
    ):
        monkeypatch.delenv(var, raising=False)
