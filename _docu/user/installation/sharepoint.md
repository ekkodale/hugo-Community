# SharePoint Integration Setup

This guide walks you through connecting a SharePoint site to Hugo so that
documents stored in a SharePoint document library can be automatically
ingested into the vector database and made available through the chat
interface.

The setup has four parts:

1. Register an application in **Microsoft Entra ID** (Azure AD).
2. Grant the app permission to read SharePoint content.
3. (Optional, but recommended) Restrict access to a single site using
   `Sites.Selected`.
4. Configure the Hugo `data-ingestion` service with the credentials.

> **Audience:** Hugo administrators with access to both the Hugo deployment
> and the Microsoft Entra ID tenant of the target SharePoint site.

---

## 1. Register the App in Microsoft Entra ID

1. Open [Entra ID](https://entra.microsoft.com/) and go to
   **App registrations → New registration**.
2. Fill in:
    - **Name:** e.g. `hugo-sharepoint-ingestion`
    - **Supported account types:** *Accounts in this organizational directory only (Single tenant)*
    - **Redirect URI:** leave empty (not used for daemon access)
3. Click **Register**.

After registration, note down the following values from the app's
**Overview** page — you will need them later:

| Value                                | Maps to env variable        |
| ------------------------------------ | --------------------------- |
| Application (client) ID              | `SHAREPOINT_CLIENT_ID`      |
| Directory (tenant) ID                | `SHAREPOINT_TENANT_ID`      |

![App registration overview](../screenshots/sharepoint_app_overview.png)

---

## 2. Create a Client Secret

1. In the app registration, go to **Certificates & secrets → Client secrets → New client secret**.
2. Give it a description (e.g. `hugo-ingestion`) and choose an expiry
   (24 months recommended).
3. Click **Add** and **immediately copy the `Value`** — it will not be
   shown again.
4. **(Recommended)** Set an expiry reminder in your calendar a few weeks before the secret
   expires, so you have time to generate a new one and update the Hugo
   env variable before the old one stops working.

This value goes into `SHAREPOINT_CLIENT_SECRET`.

![Client secret](../screenshots/sharepoint_client_secret.png)

> Treat the secret like a password. Store it only in `_docker/.env.data-ingestion`,
> never in source control.

---

## 3. Grant Microsoft Graph Permissions

1. In the app registration, open **API permissions → Add a permission → Microsoft Graph → Application permissions**.
2. Choose **one** of the two permission models:

### Option A — `Sites.Read.All` (read all sites in the tenant)

Simple to set up, but the app can read every SharePoint site in the
tenant. Suitable only if that is acceptable for your organization.

- Add **`Sites.Read.All`** (Application).

### Option B — `Sites.Selected` (recommended)

The app can only access SharePoint sites that are explicitly granted to
it. Requires one extra step in section 4 below.

- Add **`Sites.Selected`** (Application).

### Grant admin consent

After adding the permission, click **Grant admin consent for &lt;tenant&gt;**.
The status column must change to a green checkmark — otherwise the
ingestion will fail with `403 Forbidden`.

![API permissions](../screenshots/sharepoint_api_permissions.png)

---

## 4. (Sites.Selected only) Grant the App Access to the Site

If you chose **`Sites.Selected`** in section 3, the app still has no
access to any site yet. You need to grant it explicitly via the
Microsoft Graph API. The easiest way is the
[Graph Explorer](https://developer.microsoft.com/en-us/graph/graph-explorer).

1. Sign in to Graph Explorer with a **tenant admin account**.
2. Look up the **site ID** with a `GET` request:

    ```http
    GET https://graph.microsoft.com/v1.0/sites/{hostname}:/sites/{site-name}
    ```

    Example:

    ```http
    GET https://graph.microsoft.com/v1.0/sites/contoso.sharepoint.com:/sites/MyTeamSite
    ```

    Copy the `id` field from the response — it looks like
    `contoso.sharepoint.com,4fc2e335-…,83febf8a-…`.

3. Grant the app read access to that site with a `POST`:

    ```http
    POST https://graph.microsoft.com/v1.0/sites/{site-id}/permissions
    Content-Type: application/json

    {
      "roles": ["read"],
      "grantedToIdentities": [{
        "application": {
          "id":          "<SHAREPOINT_CLIENT_ID>",
          "displayName": "hugo-sharepoint-ingestion"
        }
      }]
    }
    ```

4. A `201 Created` response confirms the grant. The app can now read
   files from this site only.

> Repeat step 3 for every additional site you want to expose.

---

## 5. (Optional) Add an `AllowIngestion` Column to the Library

By default Hugo ingests **all supported files** from the configured
library. If you want users to opt files in individually, you can use the
built-in `AllowIngestion` filter.

1. Open the SharePoint document library in the browser.
2. Click **Add column → Yes/No** and name it exactly **`AllowIngestion`**.
3. Set the default value to **No**.
4. For every file you want to be ingested, edit the column and set it
   to **Yes**.

Enable the filter in Hugo by setting `SHAREPOINT_REQUIRE_ALLOW_INGESTION=true`
(see next section). When the filter is active, files without an explicit
`Yes` are skipped — and if you later remove the flag from a file, its
chunks are removed from Qdrant on the next DAG run.

---

## 6. Configure the Hugo `.env.data-ingestion` File

Open `_docker/.env.data-ingestion` and set the following variables:

```env
# --- SharePoint credentials (required) ---
SHAREPOINT_TENANT_ID=<Directory (tenant) ID>
SHAREPOINT_CLIENT_ID=<Application (client) ID>
SHAREPOINT_CLIENT_SECRET=<Client secret value>
SHAREPOINT_SITE_URL=https://<tenant>.sharepoint.com/sites/<site-name>

# --- Optional ---
# Explicit drive (document library) ID. Leave empty to use the default library.
SHAREPOINT_DRIVE_ID=
# Graph API request timeout in seconds
SHAREPOINT_API_TIMEOUT=30
# Per-file download timeout in seconds
SHAREPOINT_DOWNLOAD_TIMEOUT=120
# Per-file Docling conversion timeout in seconds
SHAREPOINT_DOCLING_TIMEOUT=300
# Set to true to ingest only files with the AllowIngestion column set to Yes
SHAREPOINT_REQUIRE_ALLOW_INGESTION=false
# Which custom library columns to store as metadata. Empty = ingest ALL custom
# columns (SharePoint system fields filtered out). To restrict, list column
# internal names, e.g. Abteilung,Projektnummer,Status. See note below.
SHAREPOINT_METADATA_COLUMNS=
```

> The embeddings are written to the shared `QDRANT_COLLECTION` (default
> `hugo-knowledge`), configured once for all ingestion sources.
>
> **Custom column metadata & data protection:** with `SHAREPOINT_METADATA_COLUMNS`
> empty, every custom library column is stored alongside each document. SharePoint's
> built-in person fields (author, editor) are always excluded, but a **custom**
> column holding personal data (e.g. a "Responsible person" column) would be
> ingested. If that is a concern, set an allow-list of exactly the columns you want.

Run the start command of the data ingestion again so the new variables take effect, see [Airflow](../../developer/data-ingestion/airflow.md#starting-airflow).

---

## 7. Verify the Setup

1. Open the Airflow UI at <http://localhost:8088>.
2. Find the **`sharepoint_retrieval`** DAG and trigger a run manually.
3. Check the task logs:
    - `get_sharepoint_oauth_token_task` should succeed.
    - `get_sharepoint_files_task` should log
      `Found <N> supported files; <M> modified after …`.
    - The downstream `chunk_embed_store_task` should push points into
      Qdrant.
4. After the run, the documents are in the configured Qdrant collection. hugoMCP makes them searchable in the chat, see the [hugoMCP overview](../../project/mcp-integration.md).

---

## Troubleshooting

| Symptom                                              | Likely cause / fix                                                                                       |
| ---------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| `401 Unauthorized` from `/oauth2/v2.0/token`         | Wrong `SHAREPOINT_CLIENT_SECRET` or expired secret. Generate a new one (section 2).                      |
| `403 Forbidden` on `/sites/...`                      | Admin consent missing (section 3) or `Sites.Selected` grant missing for the site (section 4).            |
| `404 Not Found` on `/sites/{site}`                   | `SHAREPOINT_SITE_URL` does not match an existing site. Check the URL by opening it in the browser first. |
| `Found 0 supported files`                            | The library is empty, contains only unsupported file types, or the filter is excluding everything.       |
| All files skipped despite content in the library     | `SHAREPOINT_REQUIRE_ALLOW_INGESTION=true` but no files have `AllowIngestion = Yes`. Either flip files or set the variable back to `false`. |
| `WriteTimeout` / `ReadTimeout` during ingestion      | Increase `QDRANT_TIMEOUT` / `LITELLM_TIMEOUT` / `SHAREPOINT_DOWNLOAD_TIMEOUT` in the env file.           |

### Supported file types

`.pdf`, `.docx`, `.pptx`, `.xlsx`, `.txt`, `.md`, `.html`

All other file types are silently skipped during enumeration.
