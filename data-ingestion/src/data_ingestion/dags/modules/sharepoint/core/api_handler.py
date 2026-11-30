"""Microsoft Graph API HTTP call helpers for SharePoint.

Low-level HTTP calls used by :mod:`core.sharepoint.retriever`.
v1: barebones, no throttling backoff or large-file handling.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

import requests

logger = logging.getLogger(__name__)

GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def fetch_oauth_token(
    tenant_id: str,
    client_id: str,
    client_secret: str,
    timeout: int = 30,
) -> tuple[str, datetime]:
    """Acquire a Microsoft Graph access token via OAuth 2.0 client credentials.

    Args:
        tenant_id: Azure Entra ID directory (tenant) ID.
        client_id: App registration application (client) ID.
        client_secret: App registration client secret value.
        timeout: Request timeout in seconds.

    Returns:
        Tuple of (access_token, expires_at) where expires_at is a timezone-aware
        UTC datetime with a 60s safety buffer applied.

    Raises:
        requests.RequestException: If the HTTP request fails.
        ValueError: If the response is missing the expected fields.
    """
    token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    data = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": "https://graph.microsoft.com/.default",
    }
    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    try:
        logger.info(f"Fetching Graph access token for tenant {tenant_id}")
        response = requests.post(token_url, headers=headers, data=data, timeout=timeout)
        response.raise_for_status()

        token_data = response.json()
        if "access_token" not in token_data:
            raise ValueError(
                f"Token response missing 'access_token' field: {token_data}"
            )

        access_token = token_data["access_token"]
        expires_in = int(token_data.get("expires_in", 3600))
        expires_at = datetime.now(UTC) + timedelta(seconds=expires_in - 60)

        logger.info(f"Graph token acquired, expires at {expires_at.isoformat()}")
        return access_token, expires_at

    except requests.exceptions.HTTPError as e:
        if e.response is not None and e.response.status_code == 401:
            logger.error(
                "Graph OAuth failed (401): invalid tenant_id, client_id, or client_secret"
            )
        raise
    except requests.exceptions.Timeout:
        logger.error(f"Token request to {token_url} timed out after {timeout}s")
        raise


def parse_site_identifier(site_url: str) -> str:
    """Convert a SharePoint site URL into the Graph site identifier format.

    Accepts either:

    * Browser URL: ``https://contoso.sharepoint.com/sites/MySite``
    * Graph format: ``contoso.sharepoint.com:/sites/MySite``

    Returns the Graph format ``{hostname}:{server-relative-path}``,
    which can be appended to ``/sites/`` in the Graph API.

    Args:
        site_url: SharePoint site URL in either accepted form.

    Returns:
        Graph-formatted site identifier (e.g. ``contoso.sharepoint.com:/sites/MySite``).
    """
    if site_url.startswith(("http://", "https://")):
        parsed = urlparse(site_url)
        hostname = parsed.netloc
        path = parsed.path.rstrip("/")
        return f"{hostname}:{path}" if path else hostname

    # Already in Graph format
    return site_url.rstrip("/")


def resolve_site_id(
    site_identifier: str,
    bearer_token: str,
    timeout: int = 30,
) -> str:
    """Resolve a Graph site identifier to its canonical site ID.

    Args:
        site_identifier: Graph-formatted site identifier from :func:`parse_site_identifier`.
        bearer_token: Valid Graph access token.
        timeout: Request timeout in seconds.

    Returns:
        Canonical site ID (e.g. ``contoso.sharepoint.com,{guid},{guid}``).

    Raises:
        requests.RequestException: If the HTTP request fails.
    """
    url = f"{GRAPH_BASE}/sites/{site_identifier}"
    headers = {"Authorization": f"Bearer {bearer_token}"}

    response = requests.get(url, headers=headers, timeout=timeout)
    if not response.ok:
        logger.error(
            "Graph API error resolving site '%s': HTTP %s — %s",
            site_identifier,
            response.status_code,
            response.text,
        )
        response.raise_for_status()
    site_id: str = response.json()["id"]
    logger.info(f"Resolved site '{site_identifier}' to id {site_id}")
    return site_id


def resolve_default_drive_id(
    site_id: str,
    bearer_token: str,
    timeout: int = 30,
) -> str:
    """Resolve the default document library (drive) ID for a site.

    Args:
        site_id: Canonical site ID.
        bearer_token: Valid Graph access token.
        timeout: Request timeout in seconds.

    Returns:
        Default drive ID for the site.

    Raises:
        requests.RequestException: If the HTTP request fails.
    """
    url = f"{GRAPH_BASE}/sites/{site_id}/drive"
    headers = {"Authorization": f"Bearer {bearer_token}"}

    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()
    drive_id: str = response.json()["id"]
    logger.info(f"Resolved default drive for site {site_id}: {drive_id}")
    return drive_id


def fetch_children(
    drive_id: str,
    item_id: str,
    bearer_token: str,
    timeout: int = 30,
    field_columns: list[str] | None = None,
    all_fields: bool = False,
) -> list[dict[str, Any]]:
    """Fetch the children of a drive item (folder), following pagination.

    ``listItem`` is always expanded so its ``contentType`` (the SharePoint Content
    Type name) is available. Library columns are pulled in via ``listItem/fields``:

    * ``all_fields=True`` expands ``fields`` with no ``$select`` — every column on the
      item is returned (system/internal columns are filtered out later, on the write
      side). This is the default "ingest all custom columns" mode.
    * otherwise, when ``field_columns`` are given, ``fields`` is expanded with a
      ``$select`` limited to exactly those internal column names (allow-list mode) —
      the same mechanism used for the ``AllowIngestion`` opt-in column.

    Args:
        drive_id: Drive ID.
        item_id: Folder item ID, or ``"root"`` for the drive root.
        bearer_token: Valid Graph access token.
        timeout: Request timeout in seconds.
        field_columns: SharePoint internal column names to ``$select`` from
            ``listItem/fields`` (e.g. ``["AllowIngestion", "Abteilung"]``). Ignored
            when ``all_fields`` is ``True``.
        all_fields: When ``True``, expand ``listItem/fields`` without a ``$select`` so
            all columns are returned.

    Returns:
        List of raw DriveItem dictionaries (files and folders).

    Raises:
        requests.RequestException: If the HTTP request fails.
    """
    headers = {"Authorization": f"Bearer {bearer_token}"}
    children: list[dict[str, Any]] = []
    if all_fields:
        expand = "?$expand=listItem($select=contentType;$expand=fields)"
    elif field_columns:
        select = ",".join(field_columns)
        expand = (
            f"?$expand=listItem($select=contentType;$expand=fields($select={select}))"
        )
    else:
        expand = "?$expand=listItem($select=contentType)"

    if item_id == "root":
        url: str | None = f"{GRAPH_BASE}/drives/{drive_id}/root/children{expand}"
    else:
        url = f"{GRAPH_BASE}/drives/{drive_id}/items/{item_id}/children{expand}"

    while url:
        response = requests.get(url, headers=headers, timeout=timeout)
        response.raise_for_status()
        data = response.json()
        children.extend(data.get("value", []))
        url = data.get("@odata.nextLink")

    return children


def download_file(
    download_url: str,
    target_path: str,
    timeout: int = 60,
) -> None:
    """Download a file from a Graph pre-authenticated download URL.

    Streams the response body to disk to avoid loading the file into memory.

    Args:
        download_url: Pre-authenticated short-lived URL from
            ``@microsoft.graph.downloadUrl``.
        target_path: Absolute path to write the file to.
        timeout: Request timeout in seconds (default: 60, longer than other calls
            because downloads can be slow).

    Raises:
        requests.RequestException: If the download fails.
    """
    # Pre-authenticated URL must be called WITHOUT the Authorization header.
    with requests.get(download_url, stream=True, timeout=timeout) as response:
        response.raise_for_status()
        with open(target_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=64 * 1024):
                if chunk:
                    f.write(chunk)
