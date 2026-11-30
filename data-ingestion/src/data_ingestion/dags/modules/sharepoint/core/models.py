"""Data models for SharePoint content retrieval."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field
from shared.config import get_qdrant_collection


class SharePointConfig(BaseModel):
    """SharePoint service configuration loaded from environment variables.

    Attributes:
        tenant_id: Azure Entra ID directory (tenant) ID.
        client_id: App registration application (client) ID.
        client_secret: App registration client secret value.
        site_url: SharePoint site URL or Graph hostname:path identifier
            (e.g. ``https://contoso.sharepoint.com/sites/MySite``
            or ``contoso.sharepoint.com:/sites/MySite``).
        drive_id: Optional explicit drive (document library) ID.
            If not set, the site's default drive is used.
        collection: Qdrant collection name to store points in.
        timeout: HTTP request timeout in seconds.
        require_allow_ingestion: When ``True``, only files whose ``AllowIngestion``
            SharePoint column is explicitly set to ``true`` (``"1"``) are ingested.
            Files with the field unset or set to ``false`` are skipped.
            Defaults to ``False`` (all files are ingested).
        metadata_columns: Allow-list of custom SharePoint library column internal
            names to store as flat metadata keys per document (e.g.
            ``["Abteilung", "Projektnummer"]``). Configured per instance via
            ``SHAREPOINT_METADATA_COLUMNS``. **Empty (the default) means ingest all
            custom columns** (SharePoint built-in/system columns are filtered out).
            ``AllowIngestion`` is handled separately (ingestion gating) and is never
            treated as a generic metadata column, even if listed here.
    """

    tenant_id: str
    client_id: str
    client_secret: str
    site_url: str
    drive_id: str | None = None
    collection: str = Field(default_factory=get_qdrant_collection)
    timeout: int = 30
    require_allow_ingestion: bool = False
    metadata_columns: list[str] = Field(default_factory=list)


class OAuthTokenCache(BaseModel):
    """In-memory cache for a Microsoft Graph OAuth bearer token.

    Attributes:
        token: The bearer token string, or ``None`` when no token has been fetched yet.
        expires_at: UTC datetime at which the token expires (with safety buffer applied),
            or ``None`` when no token has been fetched yet.
    """

    token: str | None = None
    expires_at: datetime | None = None


class SharePointFile(BaseModel):
    """Represents a SharePoint file (Graph DriveItem) eligible for ingestion.

    Attributes:
        id: Graph DriveItem ID (stable identifier).
        name: File name including extension.
        web_url: Browser-facing URL of the file in SharePoint.
        download_url: Pre-authenticated short-lived download URL
            (``@microsoft.graph.downloadUrl``).
        last_modified: ISO 8601 last-modified timestamp.
        size: File size in bytes.
        parent_path: Folder path within the drive (e.g. ``/Shared Documents/Reports``).
        created: ISO 8601 creation timestamp (``createdDateTime``).
        content_type: File MIME type (``file.mimeType``, e.g. ``application/pdf``).
        sp_content_type: SharePoint Content Type name (``listItem.contentType.name``,
            e.g. ``"Vertrag"``), the customer's business classification of the item.
        custom_columns: Values of the configured custom library columns present on
            this item, keyed by their SharePoint internal name. Author/editor person
            fields are deliberately never captured (data protection).
    """

    id: str
    name: str
    web_url: str
    download_url: str
    last_modified: str
    size: int
    parent_path: str = ""
    created: str = ""
    content_type: str = ""
    sp_content_type: str = ""
    custom_columns: dict[str, Any] = Field(default_factory=dict)


class SharePointFilesResult(BaseModel):
    """Result returned by SharePoint file enumeration.

    Attributes:
        all_ids: Graph DriveItem IDs of every supported file currently present
            in the drive (unfiltered). Used to detect deletions by comparing
            against Qdrant.
        updated_files: Subset of files modified at or after the requested cutoff.
            Used as the ingestion (upsert) payload.
    """

    all_ids: list[str]
    updated_files: list[SharePointFile]
