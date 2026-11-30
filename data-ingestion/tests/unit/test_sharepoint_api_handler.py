"""Unit tests for SharePoint Graph API HTTP helpers.

Covers: core/sharepoint/api_handler.py
- fetch_oauth_token: success, missing field, 401, timeout, 429
- parse_site_identifier: URL formats and passthrough
- resolve_site_id: success and HTTP error
- resolve_default_drive_id: success and HTTP error
- fetch_children: single page, pagination, empty, 429
- download_file: writes to disk, HTTP error, no Authorization header
"""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest
import requests
from data_ingestion.dags.modules.sharepoint.core.api_handler import (
    download_file,
    fetch_children,
    fetch_oauth_token,
    parse_site_identifier,
    resolve_default_drive_id,
    resolve_site_id,
)


def _mock_ok_response(json_data: dict) -> MagicMock:
    """Build a mock requests.Response for a successful call."""
    mock = MagicMock()
    mock.ok = True
    mock.status_code = 200
    mock.json.return_value = json_data
    mock.raise_for_status.return_value = None
    return mock


def _mock_error_response(status_code: int) -> MagicMock:
    """Build a mock requests.Response that raises on raise_for_status."""
    mock = MagicMock()
    mock.ok = False
    mock.status_code = status_code
    mock.text = f"HTTP {status_code}"
    mock.raise_for_status.side_effect = requests.exceptions.HTTPError(response=mock)
    return mock


# ============================================================
# Tests: fetch_oauth_token
# ============================================================


class TestFetchOauthToken:
    """Tests for fetch_oauth_token()."""

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.post")
    def test_returns_token_and_expiry_on_success(self, mock_post):
        mock_post.return_value = _mock_ok_response(
            {"access_token": "tok-abc", "expires_in": 3600}
        )
        token, expires_at = fetch_oauth_token("tenant", "client", "secret", timeout=10)

        assert token == "tok-abc"
        assert expires_at.tzinfo is not None  # timezone-aware

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.post")
    def test_applies_60s_safety_buffer_to_expiry(self, mock_post):
        mock_post.return_value = _mock_ok_response(
            {"access_token": "tok", "expires_in": 3600}
        )
        before = datetime.now(UTC)
        _, expires_at = fetch_oauth_token("t", "c", "s")

        delta = expires_at - before
        # expires_in=3600 minus 60s buffer → approximately 3540s
        assert 3530 < delta.total_seconds() < 3550

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.post")
    def test_raises_value_error_when_access_token_missing(self, mock_post):
        mock_post.return_value = _mock_ok_response({"error": "invalid_client"})

        with pytest.raises(ValueError, match="access_token"):
            fetch_oauth_token("t", "c", "s")

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.post")
    def test_raises_http_error_on_401(self, mock_post):
        mock_post.return_value = _mock_error_response(401)

        with pytest.raises(requests.exceptions.HTTPError):
            fetch_oauth_token("t", "c", "s")

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.post")
    def test_raises_timeout_on_timeout(self, mock_post):
        mock_post.side_effect = requests.exceptions.Timeout()

        with pytest.raises(requests.exceptions.Timeout):
            fetch_oauth_token("t", "c", "s", timeout=1)

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.post")
    def test_raises_http_error_on_429(self, mock_post):
        """429 propagates as HTTPError — v1 has no retry logic."""
        mock_post.return_value = _mock_error_response(429)

        with pytest.raises(requests.exceptions.HTTPError):
            fetch_oauth_token("t", "c", "s")

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.post")
    def test_uses_expires_in_3600_as_default_when_missing(self, mock_post):
        mock_post.return_value = _mock_ok_response({"access_token": "tok"})
        before = datetime.now(UTC)
        _, expires_at = fetch_oauth_token("t", "c", "s")
        delta = expires_at - before
        # Default expires_in=3600, minus 60s buffer
        assert 3530 < delta.total_seconds() < 3550


# ============================================================
# Tests: parse_site_identifier
# ============================================================


class TestParseSiteIdentifier:
    """Tests for parse_site_identifier()."""

    def test_converts_https_url_to_graph_format(self):
        result = parse_site_identifier("https://contoso.sharepoint.com/sites/MySite")
        assert result == "contoso.sharepoint.com:/sites/MySite"

    def test_converts_http_url_to_graph_format(self):
        result = parse_site_identifier("http://contoso.sharepoint.com/sites/Test")
        assert result == "contoso.sharepoint.com:/sites/Test"

    def test_passthrough_when_already_graph_format(self):
        result = parse_site_identifier("contoso.sharepoint.com:/sites/MySite")
        assert result == "contoso.sharepoint.com:/sites/MySite"

    def test_strips_trailing_slash_from_graph_format(self):
        result = parse_site_identifier("contoso.sharepoint.com:/sites/MySite/")
        assert result == "contoso.sharepoint.com:/sites/MySite"

    def test_hostname_only_url_returns_hostname(self):
        result = parse_site_identifier("https://contoso.sharepoint.com")
        assert result == "contoso.sharepoint.com"


# ============================================================
# Tests: resolve_site_id
# ============================================================


class TestResolveSiteId:
    """Tests for resolve_site_id()."""

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_returns_site_id_from_response(self, mock_get):
        mock_get.return_value = _mock_ok_response(
            {"id": "contoso.sharepoint.com,guid1,guid2"}
        )
        result = resolve_site_id("contoso.sharepoint.com:/sites/Test", "token")

        assert result == "contoso.sharepoint.com,guid1,guid2"

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_sends_authorization_header(self, mock_get):
        mock_get.return_value = _mock_ok_response({"id": "site-id"})
        resolve_site_id("contoso.sharepoint.com:/sites/Test", "my-token")

        call_kwargs = mock_get.call_args[1]
        assert call_kwargs["headers"]["Authorization"] == "Bearer my-token"

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_raises_on_404(self, mock_get):
        mock_get.return_value = _mock_error_response(404)

        with pytest.raises(requests.exceptions.HTTPError):
            resolve_site_id("contoso.sharepoint.com:/sites/Missing", "token")

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_raises_on_429(self, mock_get):
        """429 propagates as HTTPError — v1 has no retry logic."""
        mock_get.return_value = _mock_error_response(429)

        with pytest.raises(requests.exceptions.HTTPError):
            resolve_site_id("contoso.sharepoint.com:/sites/Test", "token")


# ============================================================
# Tests: resolve_default_drive_id
# ============================================================


class TestResolveDefaultDriveId:
    """Tests for resolve_default_drive_id()."""

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_returns_drive_id_from_response(self, mock_get):
        mock_get.return_value = _mock_ok_response({"id": "drive-abc"})
        result = resolve_default_drive_id("site-id", "token")

        assert result == "drive-abc"

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_raises_on_403(self, mock_get):
        mock_get.return_value = _mock_error_response(403)

        with pytest.raises(requests.exceptions.HTTPError):
            resolve_default_drive_id("site-id", "token")


# ============================================================
# Tests: fetch_children (with pagination)
# ============================================================


class TestFetchChildren:
    """Tests for fetch_children() including pagination."""

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_returns_items_for_root(self, mock_get):
        mock_get.return_value = _mock_ok_response(
            {"value": [{"id": "item-1"}, {"id": "item-2"}]}
        )
        result = fetch_children("drive-1", "root", "token")

        assert len(result) == 2
        assert result[0]["id"] == "item-1"

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_uses_subfolder_url_for_non_root_item(self, mock_get):
        mock_get.return_value = _mock_ok_response({"value": [{"id": "item-3"}]})
        fetch_children("drive-1", "folder-99", "token")

        call_url = mock_get.call_args[0][0]
        assert "folder-99" in call_url
        assert "root" not in call_url

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_follows_odata_next_link_pagination(self, mock_get):
        """Fetches multiple pages until @odata.nextLink is absent."""
        page1 = _mock_ok_response(
            {
                "value": [{"id": "item-1"}],
                "@odata.nextLink": "https://graph.microsoft.com/v1.0/next-page",
            }
        )
        page2 = _mock_ok_response({"value": [{"id": "item-2"}, {"id": "item-3"}]})
        mock_get.side_effect = [page1, page2]

        result = fetch_children("drive-1", "root", "token")

        assert len(result) == 3
        assert mock_get.call_count == 2
        # Second call must use the nextLink URL
        second_call_url = mock_get.call_args_list[1][0][0]
        assert second_call_url == "https://graph.microsoft.com/v1.0/next-page"

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_returns_empty_list_for_empty_folder(self, mock_get):
        mock_get.return_value = _mock_ok_response({"value": []})
        result = fetch_children("drive-1", "root", "token")

        assert result == []

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_raises_http_error_on_429(self, mock_get):
        """429 propagates as HTTPError — v1 has no retry logic."""
        mock_get.return_value = _mock_error_response(429)

        with pytest.raises(requests.exceptions.HTTPError):
            fetch_children("drive-1", "root", "token")

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_field_columns_expand_fields_with_select(self, mock_get):
        """field_columns expand listItem/fields with a $select of exactly those columns."""
        mock_get.return_value = _mock_ok_response({"value": []})
        fetch_children(
            "drive-1", "root", "token", field_columns=["AllowIngestion", "Abteilung"]
        )

        call_url = mock_get.call_args[0][0]
        assert "$expand=listItem(" in call_url
        # contentType is always requested so sp_content_type is available
        assert "$select=contentType" in call_url
        assert "$expand=fields($select=AllowIngestion,Abteilung)" in call_url

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_no_field_columns_still_expands_listitem_for_content_type(self, mock_get):
        """Without field_columns the listItem is still expanded for contentType only."""
        mock_get.return_value = _mock_ok_response({"value": []})
        fetch_children("drive-1", "root", "token")

        call_url = mock_get.call_args[0][0]
        assert "$expand=listItem($select=contentType)" in call_url
        # fields are not expanded when there are no columns to select
        assert "$expand=fields" not in call_url

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_all_fields_expands_fields_without_select(self, mock_get):
        """all_fields=True expands listItem/fields with no $select (every column)."""
        mock_get.return_value = _mock_ok_response({"value": []})
        fetch_children("drive-1", "root", "token", all_fields=True)

        call_url = mock_get.call_args[0][0]
        assert "$expand=listItem($select=contentType;$expand=fields)" in call_url
        # no inner $select on fields when fetching all columns
        assert "fields($select=" not in call_url

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_all_fields_takes_precedence_over_field_columns(self, mock_get):
        """When all_fields is set, an explicit field_columns list is ignored."""
        mock_get.return_value = _mock_ok_response({"value": []})
        fetch_children(
            "drive-1", "root", "token", field_columns=["Abteilung"], all_fields=True
        )

        call_url = mock_get.call_args[0][0]
        assert "$expand=fields)" in call_url
        assert "Abteilung" not in call_url


# ============================================================
# Tests: download_file
# ============================================================


class TestDownloadFile:
    """Tests for download_file()."""

    def _make_streaming_mock(self, chunks: list[bytes]) -> MagicMock:
        """Build a context-manager-compatible streaming response mock."""
        mock = MagicMock()
        mock.__enter__ = lambda s: s
        mock.__exit__ = MagicMock(return_value=False)
        mock.raise_for_status.return_value = None
        mock.iter_content.return_value = chunks
        return mock

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_writes_chunks_to_disk(self, mock_get, tmp_path):
        mock_get.return_value = self._make_streaming_mock([b"hello", b" world"])
        target = tmp_path / "file.pdf"

        download_file("https://download.example.com/file", str(target))

        assert target.exists()
        assert target.read_bytes() == b"hello world"

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_skips_empty_chunks(self, mock_get, tmp_path):
        mock_get.return_value = self._make_streaming_mock([b"data", b"", b"more"])
        target = tmp_path / "file.pdf"

        download_file("https://download.example.com/file", str(target))

        assert target.read_bytes() == b"datamore"

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_raises_on_http_error(self, mock_get, tmp_path):
        mock = MagicMock()
        mock.__enter__ = lambda s: s
        mock.__exit__ = MagicMock(return_value=False)
        mock.raise_for_status.side_effect = requests.exceptions.HTTPError()
        mock_get.return_value = mock

        with pytest.raises(requests.exceptions.HTTPError):
            download_file("https://download.example.com/file", str(tmp_path / "f.pdf"))

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_does_not_send_authorization_header(self, mock_get, tmp_path):
        """Pre-authenticated URLs must be called without an Authorization header."""
        mock_get.return_value = self._make_streaming_mock([b"data"])

        download_file("https://download.example.com/file", str(tmp_path / "f.pdf"))

        # requests.get should be called WITHOUT headers kwarg (or without Authorization)
        call_kwargs = mock_get.call_args[1]
        headers = call_kwargs.get("headers") or {}
        assert "Authorization" not in headers

    @patch("data_ingestion.dags.modules.sharepoint.core.api_handler.requests.get")
    def test_uses_stream_true(self, mock_get, tmp_path):
        mock_get.return_value = self._make_streaming_mock([b"data"])

        download_file("https://download.example.com/file", str(tmp_path / "f.pdf"))

        call_kwargs = mock_get.call_args[1]
        assert call_kwargs.get("stream") is True
