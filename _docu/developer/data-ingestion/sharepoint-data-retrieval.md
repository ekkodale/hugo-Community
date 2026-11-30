# SharePoint Data Retrieval

Describes the Microsoft Graph API calls, data models, and Airflow task workflow for the `sharepoint_retrieval` DAG.

The code is in `data-ingestion/src/data_ingestion/dags/sharepoint_pipeline.py` and `dags/modules/sharepoint/` (`task.py`, `core/api_handler.py`, `core/retriever.py`, `core/models.py`). The app registration and the variables are described in [SharePoint Integration Setup](../../user/installation/sharepoint.md).

---

## 1. Microsoft Graph API

### Authentication Endpoint

**Endpoint**: `POST https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token`

**Headers**:
- `Content-Type: application/x-www-form-urlencoded`

**Request Body**:
```
grant_type=client_credentials
client_id={SHAREPOINT_CLIENT_ID}
client_secret={SHAREPOINT_CLIENT_SECRET}
scope=https://graph.microsoft.com/.default
```

**Response**:
```json
{
  "access_token": "eyJ...",
  "expires_in": 3599
}
```

**Purpose**: Obtain a bearer token for all subsequent Graph calls. The token is cached in a module-level `OAuthTokenCache` and reused for the lifetime of the DAG run. A 60-second safety buffer is applied (`expires_at = now + expires_in - 60s`); the token is refreshed automatically when it falls below the buffer.

**Implementation**: `api_handler.fetch_oauth_token()` → `retriever.get_sharepoint_oauth_token()`

---

### Site Resolution Endpoint

**Endpoint**: `GET https://graph.microsoft.com/v1.0/sites/{site_identifier}`

**Headers**:
- `Authorization: Bearer {access_token}`

**Example**: `GET /v1.0/sites/contoso.sharepoint.com:/sites/MySite`

**Response**:
```json
{ "id": "contoso.sharepoint.com,abc123,def456" }
```

**Purpose**: Resolve the human-readable site URL to the stable Graph site ID needed for all subsequent drive calls. `parse_site_identifier()` normalises browser URLs (`https://…`) to the Graph format (`hostname:/path`) before this call.

**Implementation**: `api_handler.resolve_site_id()`

---

### Drive Resolution Endpoint

**Endpoint**: `GET https://graph.microsoft.com/v1.0/sites/{site_id}/drive`

**Headers**:
- `Authorization: Bearer {access_token}`

**Response**:
```json
{ "id": "b!abc123", "name": "Documents", "driveType": "documentLibrary" }
```

**Purpose**: When `SHAREPOINT_DRIVE_ID` is not configured, this call returns the site's default document library.

**Implementation**: `api_handler.resolve_default_drive_id()`

---

### File Enumeration Endpoint

**Endpoint**: `GET https://graph.microsoft.com/v1.0/drives/{drive_id}/items/{item_id}/children`

**Headers**:
- `Authorization: Bearer {access_token}`

**Query parameter** — `listItem` is always expanded for the Content Type; library columns
are pulled either as all columns (default) or an allow-list `$select`:
```
# default (SHAREPOINT_METADATA_COLUMNS empty): all columns
?$expand=listItem($select=contentType;$expand=fields)
# allow-list (SHAREPOINT_METADATA_COLUMNS=Abteilung,Status), incl. AllowIngestion when gating:
?$expand=listItem($select=contentType;$expand=fields($select=AllowIngestion,Abteilung,Status))
```

**Response**:
```json
{
  "value": [
    {
      "id": "01ABC...",
      "name": "Report Q1.pdf",
      "size": 204800,
      "createdDateTime": "2026-04-01T09:00:00Z",
      "lastModifiedDateTime": "2026-05-20T10:30:00Z",
      "webUrl": "https://contoso.sharepoint.com/sites/MySite/Shared Documents/Report Q1.pdf",
      "@microsoft.graph.downloadUrl": "https://…",
      "file": { "mimeType": "application/pdf" },
      "folder": null,
      "parentReference": { "path": "/drives/b!abc/root:/Shared Documents" },
      "listItem": {
        "contentType": { "name": "Vertrag" },
        "fields": { "AllowIngestion": "1", "Abteilung": "Bau" }
      }
    }
  ],
  "@odata.nextLink": "https://…"
}
```

**Purpose**: Recursively enumerate all items in the drive, starting from the root (`root/children`) and following subfolders. Pagination via `@odata.nextLink` is handled automatically.

**Filtering applied after enumeration**:
1. Items with a `folder` property are queued for recursion, not collected as files.
2. Items whose extension is not in `SUPPORTED_EXTENSIONS` are skipped (`.pdf`, `.docx`, `.pptx`, `.xlsx`, `.txt`, `.md`, `.html`).
3. When `require_allow_ingestion=True`, items where `listItem.fields.AllowIngestion != "1"` are skipped. A single log line reports the total skipped count per run.
4. Custom library columns are captured from `listItem.fields`: all columns by default (SharePoint built-in/system columns filtered out), or only the columns named in `SHAREPOINT_METADATA_COLUMNS`. `AllowIngestion` is never stored as metadata.

**Implementation**: `api_handler.fetch_children()` → `retriever._enumerate_drive_recursive()`

---

### File Download

Files are downloaded using the pre-authenticated `@microsoft.graph.downloadUrl` returned by the enumeration call. No additional `Authorization` header is needed for the download request itself. Files are streamed to disk in 64 KB chunks:

```
{tmp_dir}/sharepoint-ingestion-{run_id}/{file_id}_{filename}
```

**Timeout**: controlled by `SHAREPOINT_DOWNLOAD_TIMEOUT` (default: `120` seconds).

**Implementation**: `api_handler.download_file()` → `retriever.download_sharepoint_files()`

> **Limits**: Files of any size are downloaded. There is no retry or backoff on HTTP 429. A download that fails is logged and the file is left out of that run.

---

## 2. Data Models

### `SharePointConfig`

Loaded from environment variables by `retriever.get_sharepoint_config()`.

| Field                     | Env var                              | Required | Default        | Description                                         |
| ------------------------- | ------------------------------------ | -------- | -------------- | --------------------------------------------------- |
| `tenant_id`               | `SHAREPOINT_TENANT_ID`               | Yes      | —              | Azure Entra ID directory ID                         |
| `client_id`               | `SHAREPOINT_CLIENT_ID`               | Yes      | —              | App registration client ID                          |
| `client_secret`           | `SHAREPOINT_CLIENT_SECRET`           | Yes      | —              | App registration secret                             |
| `site_url`                | `SHAREPOINT_SITE_URL`                | Yes      | —              | Site URL (browser or Graph format)                  |
| `drive_id`                | `SHAREPOINT_DRIVE_ID`                | No       | `None`            | Specific library drive ID; auto-resolved if omitted |
| `collection`              | `QDRANT_COLLECTION`                  | No       | `"hugo-knowledge"`| Qdrant collection shared by all ingestion DAGs      |
| `timeout`                 | `SHAREPOINT_API_TIMEOUT`             | No       | `30`              | HTTP timeout for metadata/auth calls (seconds)      |
| `require_allow_ingestion` | `SHAREPOINT_REQUIRE_ALLOW_INGESTION` | No       | `false`           | Opt-in filter via `AllowIngestion` column           |
| `metadata_columns`        | `SHAREPOINT_METADATA_COLUMNS`        | No       | `[]` (all)        | Custom columns to store; empty = all, else allow-list of internal names |

### `SharePointFile`

Produced by `_enumerate_drive_recursive()`, one per supported file passing all filters.

| Field           | Source                                 | Description                           |
| --------------- | -------------------------------------- | ------------------------------------- |
| `id`            | `item.id`                              | Stable Graph DriveItem ID             |
| `name`          | `item.name`                            | File name including extension         |
| `web_url`       | `item.webUrl`                          | Browser URL of the file in SharePoint |
| `download_url`  | `item["@microsoft.graph.downloadUrl"]` | Pre-authenticated download URL        |
| `last_modified` | `item.lastModifiedDateTime`            | ISO 8601 timestamp                    |
| `size`          | `item.size`                            | File size in bytes                    |
| `parent_path`   | `item.parentReference.path`            | Drive-relative folder path            |
| `created`       | `item.createdDateTime`                 | ISO 8601 creation timestamp           |
| `content_type`  | `item.file.mimeType`                   | MIME type                             |
| `sp_content_type` | `item.listItem.contentType.name`     | SharePoint Content Type name          |
| `custom_columns` | `item.listItem.fields.*`              | Configured/all custom column values (dict) |

### `SharePointFilesResult`

Returned by `get_sharepoint_files()`.

| Field           | Description                                                                                                                         |
| --------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| `all_ids`       | DriveItem IDs of every supported file currently in the drive (post extension + AllowIngestion filter). Used for deletion detection. |
| `updated_files` | Subset of `SharePointFile` objects modified at or after `last_updated_after`. Passed to the download + embedding tasks.             |

### Qdrant point metadata

Each chunk is stored in the collection `QDRANT_COLLECTION`. Next to its text and position (`text`, `chunk_index`, `page`) it carries:

| Key                    | Value                                       |
| ---------------------- | ------------------------------------------- |
| `external_id`          | `sharepoint_{DriveItem.id}`                 |
| `filename`             | Original file name                          |
| `display_name`         | Original file name                          |
| `source`               | SharePoint `webUrl` of the file             |
| `parent_path`          | Drive-relative folder path (when available) |
| `created`              | Creation timestamp (`createdDateTime`)      |
| `last_modified`        | Last-modified timestamp                     |
| `file_size`            | File size in bytes                          |
| `content_type`         | MIME type (`file.mimeType`)                 |
| `sp_content_type`      | SharePoint Content Type name                |
| *custom columns*       | Flat keys from `listItem.fields` (all, or the allow-list); `AllowIngestion` excluded; reserved-key collisions skipped |

Author and last editor are not stored, for data protection.

---

## 3. Sync Strategy

The pipeline uses a **hybrid sync** approach consistent with the other ingestion DAGs:

1. **Full enumeration every run**: all supported file IDs are collected from the drive (cheap metadata-only calls) to enable deletion detection.
2. **Incremental downloads**: only files modified since the last successful DAG run (`last_updated_after`) are downloaded and re-embedded.
3. **Deletion via diff**: `get_deleted_external_ids()` scrolls the Qdrant collection for all points with prefix `sharepoint_` and returns IDs that are no longer in `all_ids`. Removing the `AllowIngestion` flag from a file removes it from `all_ids`, which triggers deletion on the next run.

---

## 4. DAG Task Workflow

**DAG ID**: `sharepoint_retrieval`  
**Schedule**: `30 2 * * *` (2:30 AM UTC)  
**Retries**: 1

```mermaid
flowchart TD
    A[get_last_updated_after] --> B[get_sharepoint_oauth_token_task]
    B --> C[get_sharepoint_files_task]
    C --> D[extract_all_ids_task]
    C --> E[extract_updated_files_task]
    D --> F[get_deleted_ids_task]
    E --> G[download_sharepoint_files_task]
    F --> H[Processor TaskGroup]
    G --> H
    H --> I[cleanup_temp_dir_task]
```

### Task descriptions

#### `get_last_updated_after`
**Module**: `dags/shared/tasks/context_handlers.py`  
**Output**: `datetime | None` — timestamp of the last successful DAG run, or `None` for the initial full sync.

---

#### `get_sharepoint_oauth_token_task`
**Module**: `dags/modules/sharepoint/task.py`  
**Core function**: `retriever.get_sharepoint_oauth_token()`

**Input**: environment variables via `SharePointConfig`  
**Output**: `str` — bearer token

Calls `fetch_oauth_token()`, stores the result in the module-level `OAuthTokenCache`, and returns the token string for downstream tasks via XCom.

---

#### `get_sharepoint_files_task`
**Module**: `dags/modules/sharepoint/task.py`  
**Core function**: `retriever.get_sharepoint_files()`

**Inputs**: `bearer_token` (str), `last_updated_after` (datetime | str | None)  
**Output**: `SharePointFilesResult`

The task wrapper normalises the XCom-delivered `last_updated_after` value from ISO string to `datetime` before calling the core function (Airflow XCom may deserialise datetime values as strings depending on the XCom backend). The core function only accepts `datetime | None`.

---

#### `extract_all_ids_task`
**Module**: `dags/modules/sharepoint/task.py`

**Input**: `SharePointFilesResult`  
**Output**: `list[str]` — all DriveItem IDs currently in the drive

---

#### `extract_updated_files_task`
**Module**: `dags/modules/sharepoint/task.py`

**Input**: `SharePointFilesResult`  
**Output**: `list[SharePointFile]` — files to download and embed this run

---

#### `get_deleted_ids_task`
**Module**: `dags/modules/sharepoint/task.py`  
**Core function**: `retriever.get_deleted_external_ids()`

**Input**: `list[str]` (all current IDs)  
**Output**: `list[str]` — `external_id` values to delete from Qdrant

Scrolls the Qdrant collection for points where `external_id` starts with `sharepoint_`. Any stored ID not present in the current `all_ids` is returned for deletion.

**Environment variables**: `QDRANT_API_KEY`, `QDRANT_HOST`, `QDRANT_PORT`

---

#### `download_sharepoint_files_task`
**Module**: `dags/modules/sharepoint/task.py`  
**Core function**: `retriever.download_sharepoint_files()`

**Input**: `list[SharePointFile]`  
**Output**: `list[DocumentInfo]`

Downloads each file to `{tmp_dir}/sharepoint-ingestion-{run_id}/{file_id}_{filename}` using the pre-authenticated `downloadUrl`. Returns `DocumentInfo` objects pointing at the local temp paths for the Processor task group.

**Environment variable**: `SHAREPOINT_DOWNLOAD_TIMEOUT` (default: `120`)

---

#### Processor TaskGroup
**Module**: `dags/shared/tasks/processor.py` (shared with all ingestion DAGs)

Handles deletion, chunking, embedding, and Qdrant upsert. Relevant environment variables:

| Variable                     | Default | Purpose                                     |
| ---------------------------- | ------- | ------------------------------------------- |
| `QDRANT_BATCH_SIZE`          | `100`   | Points per Qdrant upsert call               |
| `QDRANT_TIMEOUT`             | `300`   | Qdrant client timeout (seconds)             |
| `LITELLM_TIMEOUT`            | `120`   | LiteLLM embedding call timeout (seconds)    |
| `SHAREPOINT_DOCLING_TIMEOUT` | value of `DOCLING_TIMEOUT` (`300`) | Time Docling gets per document in this DAG (seconds) |

The chunker (`_build_chunker()`) uses tiktoken's `cl100k_base` encoding entirely in-process. The encoding file is downloaded from OpenAI's CDN on first use; the Dockerfile pre-bakes it at build time so the container works without outbound internet access at runtime.

---

#### `cleanup_temp_dir_task`
**Module**: `dags/modules/sharepoint/task.py`

Removes the temporary download directory for the current run (`{tmp_dir}/sharepoint-ingestion-{run_id}/`) after the Processor task group has finished.
