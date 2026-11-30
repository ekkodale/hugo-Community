"""Unit tests for SharePoint retrieval logic.

Tests cover:
- get_sharepoint_config: env variable parsing and validation
- get_sharepoint_oauth_token: caching, expiry, and refresh logic
- _enumerate_drive_recursive: recursive folder traversal
- _is_supported: file extension filtering
- _to_sharepoint_file: DriveItem to SharePointFile conversion
- get_sharepoint_files: end-to-end file enumeration with cutoff filtering
- download_sharepoint_files: downloading files and building DocumentInfo
- get_deleted_external_ids: deletion detection vs Qdrant
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from data_ingestion.dags.modules.sharepoint.core.models import OAuthTokenCache, SharePointFile
from data_ingestion.dags.modules.sharepoint.core.retriever import (
    EXTERNAL_ID_PREFIX,
    _build_metadata,
    _enumerate_drive_recursive,
    _extract_custom_columns,
    _is_supported,
    _is_system_field,
    _to_sharepoint_file,
    download_sharepoint_files,
    get_deleted_external_ids,
    get_sharepoint_config,
    get_sharepoint_files,
    get_sharepoint_oauth_token,
)

# ============================================================
# Fixtures
# ============================================================


@pytest.fixture(autouse=True)
def _reset_caches():
    """Reset module-level caches between tests."""
    import data_ingestion.dags.modules.sharepoint.core.retriever as mod

    mod._config_cache = None
    mod._oauth_token_cache = OAuthTokenCache()
    yield
    mod._config_cache = None
    mod._oauth_token_cache = OAuthTokenCache()


@pytest.fixture()
def sharepoint_env(monkeypatch):
    """Set all required SharePoint environment variables."""
    monkeypatch.setenv("SHAREPOINT_TENANT_ID", "tenant-123")
    monkeypatch.setenv("SHAREPOINT_CLIENT_ID", "client-456")
    monkeypatch.setenv("SHAREPOINT_CLIENT_SECRET", "secret-789")
    monkeypatch.setenv(
        "SHAREPOINT_SITE_URL", "https://contoso.sharepoint.com/sites/Test"
    )
    monkeypatch.setenv("SHAREPOINT_DRIVE_ID", "")
    monkeypatch.setenv("QDRANT_COLLECTION", "sharepoint")
    monkeypatch.setenv("SHAREPOINT_API_TIMEOUT", "30")


def _make_drive_item(
    item_id: str,
    name: str,
    is_folder: bool = False,
    download_url: str | None = None,
    last_modified: str = "2026-05-01T10:00:00Z",
    size: int = 1024,
    parent_path: str = "/drives/d1/root:/Docs",
    created: str = "2026-04-01T09:00:00Z",
    mime_type: str = "application/pdf",
    sp_content_type: str | None = None,
    fields: dict | None = None,
) -> dict:
    """Build a raw Graph DriveItem dict for testing.

    ``sp_content_type`` and ``fields`` populate the expanded ``listItem`` (Content
    Type name and custom column values respectively).
    """
    item: dict = {
        "id": item_id,
        "name": name,
        "webUrl": f"https://contoso.sharepoint.com/{name}",
        "lastModifiedDateTime": last_modified,
        "createdDateTime": created,
        "size": size,
        "parentReference": {"path": parent_path},
    }
    if is_folder:
        item["folder"] = {"childCount": 0}
    else:
        item["file"] = {"mimeType": mime_type}
        if download_url is not None:
            item["@microsoft.graph.downloadUrl"] = download_url
        else:
            item["@microsoft.graph.downloadUrl"] = (
                f"https://download.example.com/{item_id}"
            )
    if sp_content_type is not None or fields is not None:
        list_item: dict = {}
        if sp_content_type is not None:
            list_item["contentType"] = {"name": sp_content_type}
        if fields is not None:
            list_item["fields"] = fields
        item["listItem"] = list_item
    return item


# ============================================================
# Tests: get_sharepoint_config
# ============================================================


class TestGetSharepointConfig:
    """Tests for get_sharepoint_config()."""

    def test_returns_config_from_env(self, sharepoint_env):
        config = get_sharepoint_config()

        assert config.tenant_id == "tenant-123"
        assert config.client_id == "client-456"
        assert config.client_secret == "secret-789"
        assert config.site_url == "https://contoso.sharepoint.com/sites/Test"
        assert config.drive_id is None
        assert config.collection == "sharepoint"
        assert config.timeout == 30

    def test_raises_when_tenant_id_missing(self, monkeypatch):
        monkeypatch.setenv("SHAREPOINT_CLIENT_ID", "x")
        monkeypatch.setenv("SHAREPOINT_CLIENT_SECRET", "x")
        monkeypatch.setenv("SHAREPOINT_SITE_URL", "x")
        monkeypatch.delenv("SHAREPOINT_TENANT_ID", raising=False)

        with pytest.raises(ValueError, match="SHAREPOINT_TENANT_ID"):
            get_sharepoint_config()

    def test_raises_when_client_id_missing(self, monkeypatch):
        monkeypatch.setenv("SHAREPOINT_TENANT_ID", "x")
        monkeypatch.setenv("SHAREPOINT_CLIENT_SECRET", "x")
        monkeypatch.setenv("SHAREPOINT_SITE_URL", "x")
        monkeypatch.delenv("SHAREPOINT_CLIENT_ID", raising=False)

        with pytest.raises(ValueError, match="SHAREPOINT_CLIENT_ID"):
            get_sharepoint_config()

    def test_raises_when_client_secret_missing(self, monkeypatch):
        monkeypatch.setenv("SHAREPOINT_TENANT_ID", "x")
        monkeypatch.setenv("SHAREPOINT_CLIENT_ID", "x")
        monkeypatch.setenv("SHAREPOINT_SITE_URL", "x")
        monkeypatch.delenv("SHAREPOINT_CLIENT_SECRET", raising=False)

        with pytest.raises(ValueError, match="SHAREPOINT_CLIENT_SECRET"):
            get_sharepoint_config()

    def test_raises_when_site_url_missing(self, monkeypatch):
        monkeypatch.setenv("SHAREPOINT_TENANT_ID", "x")
        monkeypatch.setenv("SHAREPOINT_CLIENT_ID", "x")
        monkeypatch.setenv("SHAREPOINT_CLIENT_SECRET", "x")
        monkeypatch.delenv("SHAREPOINT_SITE_URL", raising=False)

        with pytest.raises(ValueError, match="SHAREPOINT_SITE_URL"):
            get_sharepoint_config()

    def test_caches_config_on_second_call(self, sharepoint_env):
        config1 = get_sharepoint_config()
        config2 = get_sharepoint_config()
        assert config1 is config2

    def test_explicit_drive_id(self, sharepoint_env, monkeypatch):
        monkeypatch.setenv("SHAREPOINT_DRIVE_ID", "drive-abc")
        import data_ingestion.dags.modules.sharepoint.core.retriever as mod

        mod._config_cache = None  # reset
        config = get_sharepoint_config()
        assert config.drive_id == "drive-abc"

    def test_require_allow_ingestion_defaults_to_false(self, sharepoint_env):
        config = get_sharepoint_config()
        assert config.require_allow_ingestion is False

    def test_require_allow_ingestion_true_when_env_set(
        self, sharepoint_env, monkeypatch
    ):
        import data_ingestion.dags.modules.sharepoint.core.retriever as mod

        monkeypatch.setenv("SHAREPOINT_REQUIRE_ALLOW_INGESTION", "true")
        mod._config_cache = None
        config = get_sharepoint_config()
        assert config.require_allow_ingestion is True

    def test_require_allow_ingestion_case_insensitive(
        self, sharepoint_env, monkeypatch
    ):
        import data_ingestion.dags.modules.sharepoint.core.retriever as mod

        monkeypatch.setenv("SHAREPOINT_REQUIRE_ALLOW_INGESTION", "True")
        mod._config_cache = None
        config = get_sharepoint_config()
        assert config.require_allow_ingestion is True

    def test_metadata_columns_default_empty_means_all(self, sharepoint_env):
        """Unset SHAREPOINT_METADATA_COLUMNS -> empty list (ingest-all mode)."""
        config = get_sharepoint_config()
        assert config.metadata_columns == []

    def test_metadata_columns_parsed_trimmed_and_deduped(
        self, sharepoint_env, monkeypatch
    ):
        import data_ingestion.dags.modules.sharepoint.core.retriever as mod

        monkeypatch.setenv(
            "SHAREPOINT_METADATA_COLUMNS", " Abteilung , Projektnummer ,, Abteilung "
        )
        mod._config_cache = None
        config = get_sharepoint_config()
        assert config.metadata_columns == ["Abteilung", "Projektnummer"]

    def test_metadata_columns_strips_allow_ingestion(self, sharepoint_env, monkeypatch):
        """AllowIngestion is reserved for gating and never a generic metadata column."""
        import data_ingestion.dags.modules.sharepoint.core.retriever as mod

        monkeypatch.setenv(
            "SHAREPOINT_METADATA_COLUMNS", "AllowIngestion,Abteilung"
        )
        mod._config_cache = None
        config = get_sharepoint_config()
        assert config.metadata_columns == ["Abteilung"]


# ============================================================
# Tests: get_sharepoint_oauth_token
# ============================================================


class TestGetSharepointOauthToken:
    """Tests for get_sharepoint_oauth_token()."""

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.fetch_oauth_token")
    def test_fetches_token_on_first_call(self, mock_fetch):
        expires = datetime.now(UTC) + timedelta(hours=1)
        mock_fetch.return_value = ("token-abc", expires)

        token = get_sharepoint_oauth_token("t", "c", "s", timeout=10)

        assert token == "token-abc"
        mock_fetch.assert_called_once_with("t", "c", "s", 10)

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.fetch_oauth_token")
    def test_returns_cached_token_when_valid(self, mock_fetch):
        expires = datetime.now(UTC) + timedelta(hours=1)
        mock_fetch.return_value = ("token-abc", expires)

        token1 = get_sharepoint_oauth_token("t", "c", "s")
        token2 = get_sharepoint_oauth_token("t", "c", "s")

        assert token1 == token2
        assert mock_fetch.call_count == 1

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.fetch_oauth_token")
    def test_refetches_when_expired(self, mock_fetch):
        import data_ingestion.dags.modules.sharepoint.core.retriever as mod

        # Simulate expired cache
        mod._oauth_token_cache.token = "old-token"
        mod._oauth_token_cache.expires_at = datetime.now(UTC) - timedelta(minutes=5)

        new_expires = datetime.now(UTC) + timedelta(hours=1)
        mock_fetch.return_value = ("new-token", new_expires)

        token = get_sharepoint_oauth_token("t", "c", "s")

        assert token == "new-token"
        mock_fetch.assert_called_once()


# ============================================================
# Tests: _is_supported
# ============================================================


class TestIsSupported:
    """Tests for _is_supported() file extension check."""

    @pytest.mark.parametrize(
        "filename",
        [
            "report.pdf",
            "doc.docx",
            "slides.pptx",
            "data.xlsx",
            "readme.txt",
            "NOTES.MD",
            "page.html",
        ],
    )
    def test_supported_extensions(self, filename):
        assert _is_supported(filename) is True

    @pytest.mark.parametrize(
        "filename",
        [
            "image.png",
            "photo.jpg",
            "archive.zip",
            "video.mp4",
            "binary.exe",
            "shared.config.yaml",
            "noext",
        ],
    )
    def test_unsupported_extensions(self, filename):
        assert _is_supported(filename) is False

    def test_case_insensitive(self):
        assert _is_supported("Report.PDF") is True
        assert _is_supported("DOC.DOCX") is True


# ============================================================
# Tests: _to_sharepoint_file
# ============================================================


class TestToSharepointFile:
    """Tests for _to_sharepoint_file() DriveItem conversion."""

    def test_converts_valid_item(self):
        item = _make_drive_item("id-1", "report.pdf")
        result = _to_sharepoint_file(item)

        assert result is not None
        assert result.id == "id-1"
        assert result.name == "report.pdf"
        assert result.download_url == "https://download.example.com/id-1"
        assert result.last_modified == "2026-05-01T10:00:00Z"
        assert result.size == 1024
        assert result.parent_path == "/Docs"

    def test_returns_none_when_no_download_url(self):
        item = _make_drive_item("id-2", "file.pdf")
        del item["@microsoft.graph.downloadUrl"]
        result = _to_sharepoint_file(item)

        assert result is None

    def test_parent_path_empty_when_no_colon_in_path(self):
        item = _make_drive_item("id-3", "file.pdf", parent_path="/drives/d1/root")
        result = _to_sharepoint_file(item)

        assert result is not None
        assert result.parent_path == ""

    def test_parent_path_when_parent_ref_missing(self):
        item = _make_drive_item("id-4", "file.pdf")
        del item["parentReference"]
        result = _to_sharepoint_file(item)

        assert result is not None
        assert result.parent_path == ""

    def test_extracts_standard_metadata_fields(self):
        item = _make_drive_item(
            "id-5",
            "report.pdf",
            created="2026-03-02T08:00:00Z",
            mime_type="application/pdf",
            sp_content_type="Vertrag",
        )
        result = _to_sharepoint_file(item)

        assert result is not None
        assert result.created == "2026-03-02T08:00:00Z"
        assert result.content_type == "application/pdf"
        assert result.sp_content_type == "Vertrag"

    def test_sp_content_type_empty_when_listitem_absent(self):
        item = _make_drive_item("id-6", "report.pdf")
        result = _to_sharepoint_file(item)

        assert result is not None
        assert result.sp_content_type == ""

    def test_all_mode_captures_non_system_custom_columns(self):
        item = _make_drive_item(
            "id-7",
            "report.pdf",
            fields={
                "Abteilung": "Bau",
                "Projektnummer": "P-1234",
                "AllowIngestion": "1",
                "Author": "someone",
                "_ComplianceFlags": "x",
                "EditorLookupId": "12",
            },
        )
        # metadata_columns=None -> all mode
        result = _to_sharepoint_file(item, None)

        assert result is not None
        assert result.custom_columns == {"Abteilung": "Bau", "Projektnummer": "P-1234"}

    def test_allow_list_mode_captures_only_listed_columns(self):
        item = _make_drive_item(
            "id-8",
            "report.pdf",
            fields={"Abteilung": "Bau", "Projektnummer": "P-1234", "Status": "final"},
        )
        result = _to_sharepoint_file(item, ["Abteilung", "Status"])

        assert result is not None
        assert result.custom_columns == {"Abteilung": "Bau", "Status": "final"}


class TestIsSystemField:
    """Tests for _is_system_field() SharePoint built-in/system column detection."""

    @pytest.mark.parametrize(
        "name",
        [
            "_ComplianceFlags",
            "_UIVersionString",
            "OData__ColorTag",
            "@odata.etag",
            "Author",
            "Editor",
            "AuthorLookupId",
            "EditorLookupId",
            "ContentType",
            "Created",
            "Modified",
            "FileLeafRef",
            "Title",
            "SomeCustomLookupId",
            "MediaServiceImageTags",
            "MediaServiceOCR",
            "MediaLengthInSeconds",
            "xd_Signature",
            "xd_ProgID",
            "TaxCatchAll",
            "TaxCatchAllLabel",
        ],
    )
    def test_system_fields_detected(self, name):
        assert _is_system_field(name) is True

    @pytest.mark.parametrize(
        "name",
        ["Abteilung", "Projektnummer", "Status", "Vertragsart"],
    )
    def test_custom_fields_not_flagged(self, name):
        assert _is_system_field(name) is False


class TestExtractCustomColumns:
    """Tests for _extract_custom_columns() all-mode vs allow-list-mode."""

    def _item_with_fields(self, fields: dict) -> dict:
        return _make_drive_item("id-x", "f.pdf", fields=fields)

    def test_all_mode_filters_system_and_allow_ingestion(self):
        item = self._item_with_fields(
            {
                "Abteilung": "Bau",
                "AllowIngestion": "1",
                "Author": "a",
                "_x": "y",
                "ContentType": "Document",
            }
        )
        assert _extract_custom_columns(item, None) == {"Abteilung": "Bau"}

    def test_allow_list_mode_picks_present_columns_only(self):
        item = self._item_with_fields({"Abteilung": "Bau"})
        # "Status" not present -> silently skipped
        assert _extract_custom_columns(item, ["Abteilung", "Status"]) == {
            "Abteilung": "Bau"
        }

    def test_allow_list_never_returns_allow_ingestion(self):
        item = self._item_with_fields({"AllowIngestion": "1", "Abteilung": "Bau"})
        assert _extract_custom_columns(item, ["AllowIngestion", "Abteilung"]) == {
            "Abteilung": "Bau"
        }

    def test_returns_empty_when_no_listitem(self):
        item = _make_drive_item("id-y", "f.pdf")  # no listItem
        assert _extract_custom_columns(item, None) == {}


class TestBuildMetadata:
    """Tests for _build_metadata() payload assembly + reserved-key guard."""

    def _file(self, **overrides) -> SharePointFile:
        base = dict(
            id="item-1",
            name="report.pdf",
            web_url="https://contoso.sharepoint.com/report.pdf",
            download_url="https://download.example.com/item-1",
            last_modified="2026-05-01T10:00:00Z",
            size=2048,
            parent_path="/Reports",
            created="2026-04-01T09:00:00Z",
            content_type="application/pdf",
            sp_content_type="Vertrag",
        )
        base.update(overrides)
        return SharePointFile(**base)

    def test_includes_all_standard_fields(self):
        metadata = _build_metadata(self._file())
        assert metadata == {
            "parent_path": "/Reports",
            "created": "2026-04-01T09:00:00Z",
            "last_modified": "2026-05-01T10:00:00Z",
            "file_size": 2048,
            "content_type": "application/pdf",
            "sp_content_type": "Vertrag",
        }

    def test_omits_empty_standard_fields(self):
        f = self._file(
            parent_path="", created="", sp_content_type="", content_type="", size=0
        )
        metadata = _build_metadata(f)
        assert metadata == {"last_modified": "2026-05-01T10:00:00Z"}

    def test_flattens_custom_columns(self):
        f = self._file(custom_columns={"Abteilung": "Bau", "Projektnummer": "P-1"})
        metadata = _build_metadata(f)
        assert metadata["Abteilung"] == "Bau"
        assert metadata["Projektnummer"] == "P-1"

    def test_reserved_key_collision_is_skipped(self):
        # A custom column literally named "source" must not clobber the payload.
        f = self._file(custom_columns={"source": "malicious", "Abteilung": "Bau"})
        metadata = _build_metadata(f)
        assert "source" not in metadata
        assert metadata["Abteilung"] == "Bau"

    def test_reserved_key_collision_is_case_insensitive(self):
        # "Page"/"Source" (SharePoint PascalCase) must also be skipped, else a
        # custom "Page" column silently overwrites the real chunk page number.
        f = self._file(custom_columns={"Page": "99", "Source": "x", "Abteilung": "Bau"})
        metadata = _build_metadata(f)
        assert "Page" not in metadata
        assert "Source" not in metadata
        assert metadata["Abteilung"] == "Bau"


# ============================================================
# Tests: _enumerate_drive_recursive
# ============================================================


class TestEnumerateDriveRecursive:
    """Tests for _enumerate_drive_recursive()."""

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.fetch_children")
    def test_returns_files_only(self, mock_fetch):
        """Folders are traversed but not included in the result."""
        root_children = [
            _make_drive_item("file-1", "a.pdf"),
            _make_drive_item("folder-1", "SubFolder", is_folder=True),
        ]
        sub_children = [
            _make_drive_item("file-2", "b.docx"),
        ]
        mock_fetch.side_effect = [root_children, sub_children]

        files = _enumerate_drive_recursive("drive-1", "token", 30)

        assert len(files) == 2
        assert files[0]["id"] == "file-1"
        assert files[1]["id"] == "file-2"

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.fetch_children")
    def test_handles_empty_drive(self, mock_fetch):
        mock_fetch.return_value = []
        files = _enumerate_drive_recursive("drive-1", "token", 30)
        assert files == []

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.fetch_children")
    def test_handles_deep_nesting(self, mock_fetch):
        """Three levels of nesting: root → sub → subsub."""
        mock_fetch.side_effect = [
            [_make_drive_item("f1", "Folder1", is_folder=True)],
            [_make_drive_item("f2", "Folder2", is_folder=True)],
            [_make_drive_item("file-deep", "deep.pdf")],
        ]

        files = _enumerate_drive_recursive("drive-1", "token", 30)
        assert len(files) == 1
        assert files[0]["id"] == "file-deep"

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.fetch_children")
    def test_require_allow_ingestion_filters_out_unset_items(self, mock_fetch):
        """Files without AllowIngestion='1' are excluded when filter is active."""
        item_allowed = _make_drive_item("f1", "allowed.pdf")
        item_allowed["listItem"] = {"fields": {"AllowIngestion": "1"}}
        item_unset = _make_drive_item("f2", "unset.pdf")
        item_false = _make_drive_item("f3", "false.pdf")
        item_false["listItem"] = {"fields": {"AllowIngestion": "0"}}
        mock_fetch.return_value = [item_allowed, item_unset, item_false]

        files = _enumerate_drive_recursive(
            "drive-1", "token", 30, require_allow_ingestion=True
        )

        assert len(files) == 1
        assert files[0]["id"] == "f1"

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.fetch_children")
    def test_require_allow_ingestion_false_returns_all_files(self, mock_fetch):
        """When filter is disabled, all files are returned regardless of the column."""
        item_unset = _make_drive_item("f1", "unset.pdf")
        item_false = _make_drive_item("f2", "false.pdf")
        item_false["listItem"] = {"fields": {"AllowIngestion": "0"}}
        mock_fetch.return_value = [item_unset, item_false]

        files = _enumerate_drive_recursive(
            "drive-1", "token", 30, require_allow_ingestion=False
        )

        assert len(files) == 2

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.fetch_children")
    def test_default_all_columns_fetches_all_fields(self, mock_fetch):
        """With no allow-list (default), fetch_children is called with all_fields=True."""
        item_allowed = _make_drive_item("f1", "allowed.pdf")
        item_allowed["listItem"] = {"fields": {"AllowIngestion": "1"}}
        mock_fetch.return_value = [item_allowed]

        _enumerate_drive_recursive("drive-1", "token", 30, require_allow_ingestion=True)

        mock_fetch.assert_called_once_with(
            "drive-1", "root", "token", 30, field_columns=[], all_fields=True
        )

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.fetch_children")
    def test_allow_list_selects_columns_plus_allow_ingestion(self, mock_fetch):
        """An allow-list $selects the listed columns plus AllowIngestion when gating."""
        item_allowed = _make_drive_item(
            "f1", "allowed.pdf", fields={"AllowIngestion": "1", "Abteilung": "Bau"}
        )
        mock_fetch.return_value = [item_allowed]

        _enumerate_drive_recursive(
            "drive-1",
            "token",
            30,
            require_allow_ingestion=True,
            metadata_columns=["Abteilung"],
        )

        mock_fetch.assert_called_once_with(
            "drive-1",
            "root",
            "token",
            30,
            field_columns=["AllowIngestion", "Abteilung"],
            all_fields=False,
        )


# ============================================================
# Tests: get_sharepoint_files
# ============================================================


class TestGetSharepointFiles:
    """Tests for get_sharepoint_files()."""

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever._enumerate_drive_recursive")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_default_drive_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_site_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.parse_site_identifier")
    def test_filters_by_extension_and_cutoff(
        self, mock_parse, mock_site, mock_drive, mock_enum
    ):
        mock_parse.return_value = "contoso.sharepoint.com:/sites/Test"
        mock_site.return_value = "site-id-1"
        mock_drive.return_value = "drive-id-1"
        mock_enum.return_value = [
            _make_drive_item("f1", "old.pdf", last_modified="2026-01-01T00:00:00Z"),
            _make_drive_item("f2", "new.pdf", last_modified="2026-05-20T12:00:00Z"),
            _make_drive_item("f3", "image.png", last_modified="2026-05-20T12:00:00Z"),
        ]

        cutoff = datetime(2026, 5, 1, tzinfo=UTC)
        result = get_sharepoint_files(
            "https://contoso.sharepoint.com/sites/Test",
            bearer_token="token",
            last_updated_after=cutoff,
            timeout=30,
        )

        # image.png filtered out (unsupported)
        assert len(result.all_ids) == 2
        # Only f2 is after cutoff
        assert len(result.updated_files) == 1
        assert result.updated_files[0].id == "f2"

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever._enumerate_drive_recursive")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_default_drive_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_site_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.parse_site_identifier")
    def test_no_cutoff_includes_all(self, mock_parse, mock_site, mock_drive, mock_enum):
        mock_parse.return_value = "contoso.sharepoint.com:/sites/Test"
        mock_site.return_value = "site-id-1"
        mock_drive.return_value = "drive-id-1"
        mock_enum.return_value = [
            _make_drive_item("f1", "old.pdf", last_modified="2020-01-01T00:00:00Z"),
            _make_drive_item("f2", "new.pdf", last_modified="2026-05-20T12:00:00Z"),
        ]

        result = get_sharepoint_files(
            "https://contoso.sharepoint.com/sites/Test",
            bearer_token="token",
            last_updated_after=None,
            timeout=30,
        )

        assert len(result.all_ids) == 2
        assert len(result.updated_files) == 2

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever._enumerate_drive_recursive")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_default_drive_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_site_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.parse_site_identifier")
    def test_uses_explicit_drive_id(self, mock_parse, mock_site, mock_drive, mock_enum):
        mock_parse.return_value = "contoso.sharepoint.com:/sites/Test"
        mock_site.return_value = "site-id-1"
        mock_enum.return_value = []

        get_sharepoint_files(
            "https://contoso.sharepoint.com/sites/Test",
            bearer_token="token",
            drive_id="explicit-drive",
            timeout=30,
        )

        # Should NOT call resolve_default_drive_id when drive_id is explicitly provided
        mock_drive.assert_not_called()
        mock_enum.assert_called_once_with("explicit-drive", "token", 30, False, None)

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever._enumerate_drive_recursive")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_default_drive_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_site_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.parse_site_identifier")
    def test_skips_items_without_download_url(
        self, mock_parse, mock_site, mock_drive, mock_enum
    ):
        mock_parse.return_value = "contoso.sharepoint.com:/sites/Test"
        mock_site.return_value = "site-id-1"
        mock_drive.return_value = "drive-id-1"

        item_no_url = _make_drive_item("f1", "report.pdf")
        del item_no_url["@microsoft.graph.downloadUrl"]
        mock_enum.return_value = [item_no_url]

        result = get_sharepoint_files(
            "https://contoso.sharepoint.com/sites/Test",
            bearer_token="token",
            timeout=30,
        )

        assert len(result.all_ids) == 0
        assert len(result.updated_files) == 0

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever._enumerate_drive_recursive")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_default_drive_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_site_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.parse_site_identifier")
    def test_handles_naive_datetime_cutoff(
        self, mock_parse, mock_site, mock_drive, mock_enum
    ):
        """Naive datetime is treated as UTC (tzinfo attached automatically)."""
        mock_parse.return_value = "contoso.sharepoint.com:/sites/Test"
        mock_site.return_value = "site-id-1"
        mock_drive.return_value = "drive-id-1"
        mock_enum.return_value = [
            _make_drive_item("f1", "new.pdf", last_modified="2026-05-20T12:00:00Z"),
        ]

        result = get_sharepoint_files(
            "https://contoso.sharepoint.com/sites/Test",
            bearer_token="token",
            last_updated_after=datetime(2026, 5, 1, 0, 0, 0),  # naive, no tzinfo
            timeout=30,
        )

        assert len(result.updated_files) == 1

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever._enumerate_drive_recursive")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_default_drive_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.resolve_site_id")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.parse_site_identifier")
    def test_passes_require_allow_ingestion_to_enumerate(
        self, mock_parse, mock_site, mock_drive, mock_enum
    ):
        """require_allow_ingestion is forwarded to _enumerate_drive_recursive."""
        mock_parse.return_value = "contoso.sharepoint.com:/sites/Test"
        mock_site.return_value = "site-id-1"
        mock_drive.return_value = "drive-id-1"
        mock_enum.return_value = []

        get_sharepoint_files(
            "https://contoso.sharepoint.com/sites/Test",
            bearer_token="token",
            timeout=30,
            require_allow_ingestion=True,
        )

        mock_enum.assert_called_once_with("drive-id-1", "token", 30, True, None)


# ============================================================
# Tests: download_sharepoint_files
# ============================================================


class TestDownloadSharepointFiles:
    """Tests for download_sharepoint_files()."""

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.download_file")
    def test_downloads_and_builds_document_info(self, mock_dl):
        files = [
            SharePointFile(
                id="item-1",
                name="Report.pdf",
                web_url="https://contoso.sharepoint.com/Report.pdf",
                download_url="https://download.example.com/item-1",
                last_modified="2026-05-01T10:00:00Z",
                size=2048,
                parent_path="/Reports",
            ),
        ]

        result = download_sharepoint_files(
            files,
            run_id="manual__2026-05-22",
            collection="sharepoint",
            site_url="https://contoso.sharepoint.com/sites/Test",
            timeout=60,
        )

        assert len(result) == 1
        doc = result[0]
        assert doc.external_id == f"{EXTERNAL_ID_PREFIX}item-1"
        assert doc.filename == "Report.pdf"
        assert doc.display_name == "Report.pdf"
        assert doc.collection == "sharepoint"
        assert doc.source == "https://contoso.sharepoint.com/Report.pdf"
        assert doc.metadata == {
            "parent_path": "/Reports",
            "last_modified": "2026-05-01T10:00:00Z",
            "file_size": 2048,
        }
        assert "item-1" in doc.file_path
        mock_dl.assert_called_once()

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.download_file")
    def test_skips_failed_downloads(self, mock_dl):
        mock_dl.side_effect = Exception("Network error")

        files = [
            SharePointFile(
                id="item-1",
                name="Report.pdf",
                web_url="https://contoso.sharepoint.com/Report.pdf",
                download_url="https://download.example.com/item-1",
                last_modified="2026-05-01T10:00:00Z",
                size=2048,
            ),
        ]

        result = download_sharepoint_files(
            files,
            run_id="test-run",
            collection="sharepoint",
            site_url="https://contoso.sharepoint.com/sites/Test",
        )

        assert len(result) == 0

    def test_empty_file_list_returns_empty(self):
        result = download_sharepoint_files(
            [],
            run_id="test-run",
            collection="sharepoint",
            site_url="https://contoso.sharepoint.com/sites/Test",
        )
        assert result == []

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.download_file")
    def test_sanitizes_filename(self, mock_dl):
        files = [
            SharePointFile(
                id="item-1",
                name="path/to:file\\name.pdf",
                web_url="https://contoso.sharepoint.com/file",
                download_url="https://download.example.com/item-1",
                last_modified="2026-05-01T10:00:00Z",
                size=100,
            ),
        ]

        result = download_sharepoint_files(
            files,
            run_id="test-run",
            collection="sharepoint",
            site_url="https://contoso.sharepoint.com/sites/Test",
        )

        assert len(result) == 1
        # All problematic chars should be replaced with _
        assert "/" not in result[0].filename
        assert "\\" not in result[0].filename
        assert ":" not in result[0].filename


# ============================================================
# Tests: get_deleted_external_ids
# ============================================================


class TestGetDeletedExternalIds:
    """Tests for get_deleted_external_ids()."""

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.get_external_ids_from_qdrant")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.QdrantClient")
    def test_returns_ids_not_in_sharepoint(self, mock_client_cls, mock_get_ids):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_get_ids.return_value = {
            f"{EXTERNAL_ID_PREFIX}file-1",
            f"{EXTERNAL_ID_PREFIX}file-2",
            f"{EXTERNAL_ID_PREFIX}file-3",
        }

        # Only file-1 and file-3 still exist
        all_ids = ["file-1", "file-3"]

        deleted = get_deleted_external_ids(
            all_ids, qdrant_api_key="key", qdrant_host="host", qdrant_port="6333"
        )

        # file-2 was deleted from SharePoint
        assert deleted == [f"{EXTERNAL_ID_PREFIX}file-2"]
        mock_client.close.assert_called_once()

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.get_external_ids_from_qdrant")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.QdrantClient")
    def test_returns_empty_when_nothing_deleted(self, mock_client_cls, mock_get_ids):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_get_ids.return_value = {
            f"{EXTERNAL_ID_PREFIX}file-1",
        }

        deleted = get_deleted_external_ids(
            ["file-1"], qdrant_api_key="key", qdrant_host="host", qdrant_port="6333"
        )

        assert deleted == []

    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.get_external_ids_from_qdrant")
    @patch("data_ingestion.dags.modules.sharepoint.core.retriever.QdrantClient")
    def test_returns_empty_when_qdrant_has_nothing(self, mock_client_cls, mock_get_ids):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_get_ids.return_value = set()

        deleted = get_deleted_external_ids(
            ["file-1", "file-2"],
            qdrant_api_key="key",
            qdrant_host="host",
            qdrant_port="6333",
        )

        assert deleted == []
