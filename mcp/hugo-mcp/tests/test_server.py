"""Tests for server construction and tool registration.

The search_knowledge factory opens a real Qdrant connection at creation time, so
these tests patch TOOL_REGISTRY with a no-op factory. They cover registration
wiring only; the tool's own behaviour is tested in test_search_knowledge.py.
"""

import pytest
import server
from config import McpConfig
from server import create_server


def _config(tools):
    return McpConfig(_env_file=None, MCP_TOOLS=tools)


async def _tool_names(mcp):
    return {tool.name for tool in await mcp.list_tools()}


@pytest.fixture(autouse=True)
def _apikey(monkeypatch):
    # apikey mode (the default) requires MCP_API_KEY at construction; set one so
    # these tests target their own behaviour, not auth validation.
    monkeypatch.setenv("MCP_API_KEY", "test-key")


@pytest.fixture(autouse=True)
def _stub_tool_factory(monkeypatch):
    """Replace the real search_knowledge factory with a connection-free stub."""

    def _fake_factory(config):
        def search_knowledge(query: str) -> str:
            return "[]"

        return search_knowledge

    monkeypatch.setitem(server.TOOL_REGISTRY, "search_knowledge", _fake_factory)


def test_server_reports_configured_version():
    mcp = create_server(McpConfig(_env_file=None, MCP_SERVER_VERSION="1.2.3"))
    assert mcp.version == "1.2.3"


async def test_registers_known_tool():
    mcp = create_server(_config(["search_knowledge"]))
    assert "search_knowledge" in await _tool_names(mcp)


async def test_unknown_tool_is_skipped_not_fatal():
    mcp = create_server(_config(["search_knowledge", "does_not_exist"]))
    names = await _tool_names(mcp)
    assert "search_knowledge" in names
    assert "does_not_exist" not in names


async def test_empty_tools_starts_with_no_tools():
    mcp = create_server(_config([]))
    assert await _tool_names(mcp) == set()
