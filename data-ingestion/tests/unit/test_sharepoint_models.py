"""Unit tests for SharePoint Pydantic models.

Covers: core/sharepoint/models.py
- SharePointConfig: required fields, optional fields, default values
- OAuthTokenCache: default values, field assignment
- SharePointFile: required fields, optional parent_path default
- SharePointFilesResult: list fields
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from data_ingestion.dags.modules.sharepoint.core.models import (
    OAuthTokenCache,
    SharePointConfig,
    SharePointFile,
    SharePointFilesResult,
)
from pydantic import ValidationError


class TestSharePointConfig:
    """Tests for SharePointConfig Pydantic model."""

    def test_all_required_fields_accepted(self):
        config = SharePointConfig(
            tenant_id="tenant-123",
            client_id="client-456",
            client_secret="secret-789",
            site_url="https://contoso.sharepoint.com/sites/Test",
        )
        assert config.tenant_id == "tenant-123"
        assert config.client_id == "client-456"
        assert config.client_secret == "secret-789"
        assert config.site_url == "https://contoso.sharepoint.com/sites/Test"

    def test_drive_id_defaults_to_none(self):
        config = SharePointConfig(
            tenant_id="t", client_id="c", client_secret="s", site_url="https://x"
        )
        assert config.drive_id is None

    def test_collection_defaults_to_shared_collection(self, monkeypatch):
        # With no QDRANT_COLLECTION set, the default is the shared collection
        # all pipelines write into (no per-source default).
        monkeypatch.delenv("QDRANT_COLLECTION", raising=False)
        config = SharePointConfig(
            tenant_id="t", client_id="c", client_secret="s", site_url="https://x"
        )
        assert config.collection == "hugo-knowledge"

    def test_timeout_defaults_to_30(self):
        config = SharePointConfig(
            tenant_id="t", client_id="c", client_secret="s", site_url="https://x"
        )
        assert config.timeout == 30

    def test_drive_id_can_be_set_explicitly(self):
        config = SharePointConfig(
            tenant_id="t",
            client_id="c",
            client_secret="s",
            site_url="https://x",
            drive_id="drive-abc",
        )
        assert config.drive_id == "drive-abc"

    def test_collection_and_timeout_can_be_overridden(self):
        config = SharePointConfig(
            tenant_id="t",
            client_id="c",
            client_secret="s",
            site_url="https://x",
            collection="my-collection",
            timeout=60,
        )
        assert config.collection == "my-collection"
        assert config.timeout == 60

    def test_require_allow_ingestion_defaults_to_false(self):
        config = SharePointConfig(
            tenant_id="t", client_id="c", client_secret="s", site_url="https://x"
        )
        assert config.require_allow_ingestion is False

    def test_require_allow_ingestion_can_be_set_to_true(self):
        config = SharePointConfig(
            tenant_id="t",
            client_id="c",
            client_secret="s",
            site_url="https://x",
            require_allow_ingestion=True,
        )
        assert config.require_allow_ingestion is True

    def test_metadata_columns_defaults_to_empty_list(self):
        config = SharePointConfig(
            tenant_id="t", client_id="c", client_secret="s", site_url="https://x"
        )
        assert config.metadata_columns == []

    def test_metadata_columns_can_be_set(self):
        config = SharePointConfig(
            tenant_id="t",
            client_id="c",
            client_secret="s",
            site_url="https://x",
            metadata_columns=["Abteilung", "Projektnummer"],
        )
        assert config.metadata_columns == ["Abteilung", "Projektnummer"]

    @pytest.mark.parametrize(
        "missing_field",
        ["tenant_id", "client_id", "client_secret", "site_url"],
    )
    def test_missing_required_field_raises_validation_error(self, missing_field):
        fields = dict(
            tenant_id="t",
            client_id="c",
            client_secret="s",
            site_url="https://x",
        )
        del fields[missing_field]
        with pytest.raises(ValidationError):
            SharePointConfig(**fields)


class TestOAuthTokenCache:
    """Tests for OAuthTokenCache Pydantic model."""

    def test_defaults_are_none(self):
        cache = OAuthTokenCache()
        assert cache.token is None
        assert cache.expires_at is None

    def test_token_can_be_set(self):
        cache = OAuthTokenCache(token="bearer-xyz")
        assert cache.token == "bearer-xyz"

    def test_expires_at_can_be_set(self):
        expires = datetime(2026, 6, 1, 12, 0, 0, tzinfo=UTC)
        cache = OAuthTokenCache(expires_at=expires)
        assert cache.expires_at == expires

    def test_token_and_expiry_can_be_set_together(self):
        expires = datetime(2026, 6, 1, tzinfo=UTC)
        cache = OAuthTokenCache(token="tok", expires_at=expires)
        assert cache.token == "tok"
        assert cache.expires_at == expires


class TestSharePointFile:
    """Tests for SharePointFile Pydantic model."""

    def _valid_fields(self) -> dict:
        return dict(
            id="item-1",
            name="report.pdf",
            web_url="https://contoso.sharepoint.com/report.pdf",
            download_url="https://download.example.com/item-1",
            last_modified="2026-05-01T10:00:00Z",
            size=1024,
        )

    def test_all_required_fields_accepted(self):
        f = SharePointFile(**self._valid_fields())
        assert f.id == "item-1"
        assert f.name == "report.pdf"
        assert f.size == 1024

    def test_parent_path_defaults_to_empty_string(self):
        f = SharePointFile(**self._valid_fields())
        assert f.parent_path == ""

    def test_parent_path_can_be_set(self):
        f = SharePointFile(**self._valid_fields(), parent_path="/Reports/Q1")
        assert f.parent_path == "/Reports/Q1"

    def test_new_metadata_fields_default_to_empty(self):
        f = SharePointFile(**self._valid_fields())
        assert f.created == ""
        assert f.content_type == ""
        assert f.sp_content_type == ""
        assert f.custom_columns == {}

    def test_new_metadata_fields_can_be_set(self):
        f = SharePointFile(
            **self._valid_fields(),
            created="2026-04-01T09:00:00Z",
            content_type="application/pdf",
            sp_content_type="Vertrag",
            custom_columns={"Abteilung": "Bau", "Projektnummer": "P-1234"},
        )
        assert f.created == "2026-04-01T09:00:00Z"
        assert f.content_type == "application/pdf"
        assert f.sp_content_type == "Vertrag"
        assert f.custom_columns == {"Abteilung": "Bau", "Projektnummer": "P-1234"}

    @pytest.mark.parametrize(
        "missing_field",
        ["id", "name", "web_url", "download_url", "last_modified", "size"],
    )
    def test_missing_required_field_raises_validation_error(self, missing_field):
        fields = self._valid_fields()
        del fields[missing_field]
        with pytest.raises(ValidationError):
            SharePointFile(**fields)

    def test_size_zero_is_valid(self):
        fields = self._valid_fields()
        fields["size"] = 0
        f = SharePointFile(**fields)
        assert f.size == 0


class TestSharePointFilesResult:
    """Tests for SharePointFilesResult Pydantic model."""

    def test_empty_lists_accepted(self):
        result = SharePointFilesResult(all_ids=[], updated_files=[])
        assert result.all_ids == []
        assert result.updated_files == []

    def test_all_ids_populated(self):
        result = SharePointFilesResult(all_ids=["id-1", "id-2"], updated_files=[])
        assert len(result.all_ids) == 2

    def test_updated_files_populated(self):
        f = SharePointFile(
            id="item-1",
            name="doc.pdf",
            web_url="https://contoso.sharepoint.com/doc.pdf",
            download_url="https://download.example.com/item-1",
            last_modified="2026-05-01T10:00:00Z",
            size=512,
        )
        result = SharePointFilesResult(all_ids=["item-1"], updated_files=[f])
        assert len(result.updated_files) == 1
        assert result.updated_files[0].id == "item-1"
