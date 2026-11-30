"""Tests for the operational endpoints required by the acceptance criteria.

Covers:
- the unauthenticated /health endpoint and its documented JSON body;
- the MCP `initialize` handshake reporting server name + version;
- the advertised `tools.listChanged` capability (clients are notified of
  tool-list changes).
"""

import pytest
import server
from config import McpConfig
from fastmcp import Client
from server import create_server
from starlette.testclient import TestClient


@pytest.fixture(autouse=True)
def _apikey(monkeypatch):
    # apikey mode (the default) requires MCP_API_KEY at construction; set one so
    # these tests target their own behaviour, not auth validation.
    monkeypatch.setenv("MCP_API_KEY", "test-key")


@pytest.fixture(autouse=True)
def _stub_tool_factory(monkeypatch):
    """Replace the real search_knowledge factory with a connection-free stub.

    The factory otherwise opens a Qdrant connection at creation time; these
    tests only exercise the operational endpoints and capability advertisement.
    """

    def _fake_factory(config):
        def search_knowledge(query: str) -> str:
            return "[]"

        return search_knowledge

    monkeypatch.setitem(server.TOOL_REGISTRY, "search_knowledge", _fake_factory)


def _server(**overrides):
    cfg = McpConfig(_env_file=None, **overrides)
    return create_server(cfg)


# ── /health ─────────────────────────────────────────────────────────────────


def test_health_returns_ok_without_auth():
    mcp = _server(MCP_SERVER_NAME="hugo-test", MCP_SERVER_VERSION="1.2.3")
    with TestClient(mcp.http_app()) as client:
        resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body == {"status": "ok", "server": "hugo-test", "version": "1.2.3"}


# ── MCP initialize handshake ─────────────────────────────────────────────────


async def test_initialize_reports_name_and_version():
    mcp = _server(MCP_SERVER_NAME="hugo-test", MCP_SERVER_VERSION="1.2.3")
    async with Client(mcp) as client:
        info = client.initialize_result.serverInfo
    assert info.name == "hugo-test"
    assert info.version == "1.2.3"


async def test_advertises_tools_list_changed_capability():
    # AC: connected clients are notified of tool-list changes via
    # tools/list_changed — the server must advertise the listChanged capability.
    mcp = _server(MCP_TOOLS=["search_knowledge"])
    async with Client(mcp) as client:
        tools_cap = client.initialize_result.capabilities.tools
    assert tools_cap is not None
    assert tools_cap.listChanged is True
