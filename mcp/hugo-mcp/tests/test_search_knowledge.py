"""Tests for the search_knowledge tool.

The tool embeds the query via LiteLLM (httpx) and searches Qdrant. Both backends
are mocked here so the tests run without any network connection while still
exercising the real tool logic: request wiring, result formatting, source
handling, score threshold, and error paths.
"""

import json
from types import SimpleNamespace

import httpx
import pytest
import tools.search_knowledge as knowledge
from config import McpConfig
from tools.search_knowledge import _SEARCH_KNOWLEDGE_DOC, create_search_knowledge_tool


@pytest.fixture(autouse=True)
def _apikey(monkeypatch):
    # apikey mode (the default) requires MCP_API_KEY at construction; set one so
    # these tests target their own behaviour, not auth validation.
    monkeypatch.setenv("MCP_API_KEY", "test-key")


def _real_config(**overrides):
    base = {
        "_env_file": None,
        "QDRANT_URL": "http://qdrant.test:6333",
        "QDRANT_COLLECTION_NAME": "documents",
        "LITELLM_BASE_URL": "http://litellm.test:4000/v1",
    }
    base.update(overrides)
    return McpConfig(**base)


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class _FakeHttpClient:
    """Stand-in for httpx.Client that records the embedding request and replies
    with a fixed embedding vector."""

    last_call: dict = {}

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def post(self, url, headers=None, json=None):
        _FakeHttpClient.last_call = {"url": url, "headers": headers, "json": json}
        return _FakeResponse({"data": [{"embedding": [0.1, 0.2, 0.3]}]})


def _point(score, payload):
    return SimpleNamespace(id="pt", score=score, payload=payload)


class _FakeQdrant:
    """Stand-in for QdrantClient that records query params and returns fixed points."""

    last_params: dict = {}

    def __init__(self, points):
        self._points = points

    def query_points(self, **params):
        _FakeQdrant.last_params = params
        return SimpleNamespace(points=self._points)


@pytest.fixture
def patch_backends(monkeypatch):
    """Patch httpx.Client and QdrantClient inside the knowledge module.

    Returns a setup function that installs a QdrantClient returning the given
    points. httpx is always stubbed to return a constant embedding vector.
    """

    def _setup(points):
        monkeypatch.setattr(knowledge.httpx, "Client", _FakeHttpClient)
        monkeypatch.setattr(
            knowledge, "QdrantClient", lambda **kwargs: _FakeQdrant(points)
        )

    return _setup


# ── Config validation ─────────────────────────────────────────────────────────


def test_missing_config_raises():
    cfg = McpConfig(_env_file=None)
    with pytest.raises(ValueError) as exc:
        create_search_knowledge_tool(cfg)
    assert "QDRANT_URL" in str(exc.value)


# ── Result formatting ──────────────────────────────────────────────────────────


def test_formats_results_with_nested_source(patch_backends):
    patch_backends(
        [
            _point(
                0.93121,
                {
                    "text": "Urlaubsanträge 6 Wochen im Voraus.",
                    "metadata": {
                        "source": "https://wiki.example.com/hr/urlaub",
                        "display_name": "HR-Richtlinien",
                    },
                },
            )
        ]
    )
    search = create_search_knowledge_tool(_real_config())
    results = json.loads(search("urlaub"))

    assert results == [
        {
            "score": 0.9312,
            "text": "Urlaubsanträge 6 Wochen im Voraus.",
            "source": {
                "name": "HR-Richtlinien",
                "url": "https://wiki.example.com/hr/urlaub",
            },
        }
    ]


def test_source_from_top_level_filename(patch_backends):
    patch_backends(
        [
            _point(
                0.5,
                {
                    "text": "Top-level source fields.",
                    "source": "https://wiki.example.com/doc",
                    "filename": "doc.md",
                },
            )
        ]
    )
    search = create_search_knowledge_tool(_real_config())
    results = json.loads(search("q"))
    assert results[0]["source"] == {
        "name": "doc.md",
        "url": "https://wiki.example.com/doc",
    }


def test_source_omitted_when_incomplete(patch_backends):
    # URL present but no label → no source attached.
    patch_backends([_point(0.5, {"text": "No label.", "source": "https://x.test"})])
    search = create_search_knowledge_tool(_real_config())
    results = json.loads(search("q"))
    assert "source" not in results[0]


def test_points_without_text_are_skipped(patch_backends):
    patch_backends(
        [
            _point(0.9, {"metadata": {"source": "https://x.test", "filename": "a"}}),
            _point(0.8, {"text": "kept"}),
        ]
    )
    search = create_search_knowledge_tool(_real_config())
    results = json.loads(search("q"))
    assert len(results) == 1
    assert results[0]["text"] == "kept"


# ── Tool description ─────────────────────────────────────────────────────────


def test_description_defaults_to_builtin():
    search = create_search_knowledge_tool(_real_config())
    assert search.__doc__ == _SEARCH_KNOWLEDGE_DOC


def test_description_override_applied():
    custom = "Custom description\nwith multiple lines."
    search = create_search_knowledge_tool(
        _real_config(SEARCH_KNOWLEDGE_DESCRIPTION=custom)
    )
    assert search.__doc__ == custom


def test_blank_description_falls_back_to_builtin():
    # Docker Compose substitutes an empty string for an unset variable; that
    # must not blank out the tool description.
    search = create_search_knowledge_tool(
        _real_config(SEARCH_KNOWLEDGE_DESCRIPTION="   ")
    )
    assert search.__doc__ == _SEARCH_KNOWLEDGE_DOC


# ── Request wiring ───────────────────────────────────────────────────────────


def test_embedding_request_uses_configured_model_and_key(patch_backends):
    patch_backends([_point(0.5, {"text": "x"})])
    search = create_search_knowledge_tool(
        _real_config(EMBEDDING_MODEL="my-model", LITELLM_API_KEY="secret")
    )
    search("hello")
    call = _FakeHttpClient.last_call
    assert call["url"] == "http://litellm.test:4000/v1/embeddings"
    assert call["json"] == {"model": "my-model", "input": "hello"}
    assert call["headers"]["Authorization"] == "Bearer secret"


def test_base_url_normalised_when_v1_missing(patch_backends):
    patch_backends([_point(0.5, {"text": "x"})])
    search = create_search_knowledge_tool(
        _real_config(LITELLM_BASE_URL="http://litellm.test:4000")
    )
    search("hello")
    assert _FakeHttpClient.last_call["url"] == "http://litellm.test:4000/v1/embeddings"


def test_score_threshold_passed_to_qdrant(patch_backends):
    patch_backends([_point(0.5, {"text": "x"})])
    search = create_search_knowledge_tool(_real_config(QDRANT_SCORE_THRESHOLD=0.35))
    search("q")
    assert _FakeQdrant.last_params["score_threshold"] == 0.35


def test_score_threshold_omitted_when_unset(patch_backends):
    patch_backends([_point(0.5, {"text": "x"})])
    search = create_search_knowledge_tool(_real_config())
    search("q")
    assert "score_threshold" not in _FakeQdrant.last_params


def test_results_limit_passed_to_qdrant(patch_backends):
    patch_backends([_point(0.5, {"text": "x"})])
    search = create_search_knowledge_tool(_real_config(QDRANT_RESULTS_LIMIT=3))
    search("q")
    assert _FakeQdrant.last_params["limit"] == 3


# ── Error paths ────────────────────────────────────────────────────────────────


def test_embedding_failure_returns_structured_error(monkeypatch):
    class _FailingHttp(_FakeHttpClient):
        def post(self, url, headers=None, json=None):
            raise httpx.ConnectError("boom")

    monkeypatch.setattr(knowledge.httpx, "Client", _FailingHttp)
    monkeypatch.setattr(knowledge, "QdrantClient", lambda **kwargs: _FakeQdrant([]))
    search = create_search_knowledge_tool(_real_config())
    out = json.loads(search("q"))
    assert out["error"] == "embedding_failed"


def test_qdrant_failure_returns_structured_error(monkeypatch):
    class _FailingQdrant(_FakeQdrant):
        def query_points(self, **params):
            raise RuntimeError("qdrant down")

    monkeypatch.setattr(knowledge.httpx, "Client", _FakeHttpClient)
    monkeypatch.setattr(
        knowledge, "QdrantClient", lambda **kwargs: _FailingQdrant([])
    )
    search = create_search_knowledge_tool(_real_config())
    out = json.loads(search("q"))
    assert out["error"] == "search_failed"
