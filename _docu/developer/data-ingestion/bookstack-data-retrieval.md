# BookStack Data Retrieval

The DAG `bookstack_retrieval` retrieves BookStack pages as Markdown and stores the non-empty pages as embedded points in Qdrant. It runs every day at 01:00 UTC. The code is in `data-ingestion/src/data_ingestion/dags/bookstack_pipeline.py` and `dags/modules/bookstack/`.

## Configuration

Create an API token in BookStack, see the [BookStack setup guide](../bookstack/setup-guide.md#rest-api), and set the variables in `_docker/.env.data-ingestion`:

| Variable | Default | Description |
| --- | --- | --- |
| `BOOKSTACK_API_TOKEN_ID` | required | ID of the API token |
| `BOOKSTACK_API_TOKEN_SECRET` | required | Secret of the API token |
| `BOOKSTACK_EXTERNAL_HOST` | `local-bookstack` | Host name of BookStack as the Airflow containers reach it. The template sets `${COMPANY_NAME}-bookstack`. |
| `BOOKSTACK_EXTERNAL_PORT` | `80` | Port of BookStack inside the Docker network |
| `BOOKSTACK_API_TIMEOUT` | `30` | Timeout of an API request in seconds |
| `BOOKSTACK_APP_URL` | `http://<host>:<port>` from the two variables above | Base URL of the links that are stored as source of each page. Set it to the address users open BookStack at, for example `http://localhost:6875`. |

The token belongs to a BookStack user. The DAG ingests the pages this user can see.

## BookStack API

The API documentation of your instance is at `http://localhost:6875/api/docs`.

Endpoints the DAG calls:

- `GET /api/pages`: a listing of the pages visible to the user
- `GET /api/chapters`: the chapters, to find the chapter of each page
- `GET /api/pages/{id}/export/markdown`: one page as a Markdown file

Example of an entry in the response of `GET /api/pages`:

```json
{
  "id": 1,
  "book_id": 1,
  "chapter_id": 1,
  "name": "How to create page content",
  "slug": "how-to-create-page-content",
  "priority": 0,
  "draft": false,
  "revision_count": 3,
  "template": false,
  "created_at": "2019-05-05T21:49:58.000000Z",
  "updated_at": "2020-07-04T15:50:58.000000Z",
  "created_by": 1,
  "updated_by": 1,
  "owned_by": 1,
  "editor": "wysiwyg",
  "book_slug": "example-book"
}
```

## Data Retrieval

Each run lists all pages and compares their `updated_at` with the date of the last successful run, see [Define Date of Last Execution](airflow.md#define-date-of-last-execution). Only pages changed since then are exported and stored again. Pages that exist in Qdrant but are gone from BookStack are deleted from Qdrant.

A page is exported to a temporary file and handed to the shared processing with these attributes:

- `file_path`: temporary file path
- `external_id`: `bookstack_{page.id}`
- `filename`: `{page.id}_{page.slug}`, with `_` in place of `-`
- `display_name`: `page.name`
- `collection`: the value of `QDRANT_COLLECTION`
- `source`: `{BOOKSTACK_APP_URL}/books/{page.book_slug}/page/{page.slug}`
- `metadata.page_structure`: `{book_slug}/{chapter_slug}/{page.slug}`, without the chapter for pages outside a chapter

## Data Validation

Valid Markdown files are:
- non-empty

## DAG

```mermaid
flowchart TD
	A[get_last_updated_after] --> B[get_bookstack_pages_task <br> GET /api/pages]
	B --> C[extract_all_page_ids_task]
	B --> D[extract_updated_pages_task]
	C --> E[get_deleted_external_ids_task]
	D --> F[get_bookstack_pages_metadata_task <br> GET /api/chapters]
	D --> G[get_bookstack_pages_markdown_task <br> GET /api/pages/id/export/markdown]
	F --> H[process_bookstack_pages_task <br> Assemble data object]
	G --> H
	E --> P[processor task group]
	H --> P
	P --> I[cleanup_temp_dir_task]
```

1. `get_last_updated_after`: determines the date since which pages count as changed.
2. `get_bookstack_pages_task`: retrieves the list of pages with `GET /api/pages`.
3. `extract_all_page_ids_task` and `extract_updated_pages_task`: split the result into the IDs of all pages and the pages changed since the last run.
4. `get_deleted_external_ids_task`: finds the `external_id` values in Qdrant that start with `bookstack_` and have no page in BookStack anymore.
5. `get_bookstack_pages_metadata_task`: builds source link and page structure for each changed page.
6. `get_bookstack_pages_markdown_task`: exports each changed page with `GET /api/pages/{id}/export/markdown`.
7. `process_bookstack_pages_task`: assembles the data object for the shared processing.
8. Task group `processor`: deletes, chunks, embeds and stores, see [Shared processing](airflow.md#shared-processing).
9. `cleanup_temp_dir_task`: removes the temporary files of the run.
