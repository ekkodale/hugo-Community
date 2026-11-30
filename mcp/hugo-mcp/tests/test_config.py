"""Tests for configuration loading and version resolution."""

import config as config_module
import pytest
from config import McpConfig, _package_version


@pytest.fixture(autouse=True)
def _apikey(monkeypatch):
    # apikey mode (the default) requires MCP_API_KEY at construction; set one so
    # these tests target their own behaviour, not auth validation.
    monkeypatch.setenv("MCP_API_KEY", "test-key")


def test_defaults_load_without_env(monkeypatch):
    # Clear any ambient env so we exercise the declared defaults.
    for var in ("MCP_SERVER_NAME", "MCP_TRANSPORT", "MCP_SERVER_PORT", "MCP_TOOLS"):
        monkeypatch.delenv(var, raising=False)
    cfg = McpConfig(_env_file=None)
    assert cfg.mcp_server_name == "hugo"
    assert cfg.mcp_transport == "streamable-http"
    assert cfg.mcp_server_port == 8090
    assert cfg.mcp_tools == []


def test_env_overrides_defaults(monkeypatch):
    monkeypatch.setenv("MCP_SERVER_NAME", "custom")
    monkeypatch.setenv("MCP_TOOLS", '["search_knowledge"]')
    cfg = McpConfig(_env_file=None)
    assert cfg.mcp_server_name == "custom"
    assert cfg.mcp_tools == ["search_knowledge"]


def test_version_falls_back_when_package_missing(monkeypatch):
    def _raise(_name):
        raise config_module.PackageNotFoundError

    monkeypatch.setattr(config_module, "version", _raise)
    assert _package_version() == "0.0.0+unknown"


def test_version_uses_package_metadata(monkeypatch):
    monkeypatch.setattr(config_module, "version", lambda _name: "9.9.9")
    assert _package_version() == "9.9.9"


def test_server_version_overridable_via_env(monkeypatch):
    monkeypatch.setenv("MCP_SERVER_VERSION", "1.2.3")
    cfg = McpConfig(_env_file=None)
    assert cfg.mcp_server_version == "1.2.3"


def test_empty_results_limit_falls_back_to_default(monkeypatch):
    # Docker Compose substitutes `${QDRANT_RESULTS_LIMIT:-}` to an empty string
    # when unset; this must fall back to the default rather than crash startup.
    monkeypatch.setenv("QDRANT_RESULTS_LIMIT", "")
    cfg = McpConfig(_env_file=None)
    assert cfg.qdrant_results_limit == 10


def test_empty_score_threshold_falls_back_to_none(monkeypatch):
    monkeypatch.setenv("QDRANT_SCORE_THRESHOLD", "")
    cfg = McpConfig(_env_file=None)
    assert cfg.qdrant_score_threshold is None
