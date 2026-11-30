# BookStack setup guide

BookStack is an open-source wiki. In hugo it has three roles:

- a wiki for documentation and knowledge sharing
- a data source for the pipeline `bookstack_retrieval`, see [BookStack data retrieval](../data-ingestion/bookstack-data-retrieval.md)
- a service with sign-in through Keycloak (OIDC)

BookStack is part of the base stack (`_docker/docker-compose.base.yml`). It runs the image `lscr.io/linuxserver/bookstack` with its own MariaDB 11.

## Setup

All commands run in `_docker/`.

### Step 1: Set the values in `.env.base`

```bash
BOOKSTACK_APP_KEY=base64:<generated key>
BOOKSTACK_DB_PASSWORD=<generate-a-password>
BOOKSTACK_DB_ROOT_PASSWORD=<generate-a-root-password>
```

Generate the application key with:

```bash
docker run --rm --entrypoint /bin/bash lscr.io/linuxserver/bookstack:25.02.3 appkey
```

In Git Bash on Windows write `//bin/bash`. BookStack encrypts data with this key, so keep it for as long as you keep the data.

### Step 2: Start BookStack

BookStack starts with the base stack:

```bash
docker compose --env-file .env.base -f docker-compose.base.yml up -d
```

To start only BookStack and its database:

```bash
docker compose --env-file .env.base -f docker-compose.base.yml up -d bookstack
```

### Step 3: Verify

- Open `http://localhost:6875`
- Login with the default credentials of BookStack: `admin@admin.com` / `password`
- Change the default admin password

## Environment Variables Reference

All variables are set in `_docker/.env.base`.

### Application Settings

| Variable | Description | Default |
| --- | --- | --- |
| `BOOKSTACK_IMAGE_TAG` | BookStack Docker image tag | `25.02.3` |
| `BOOKSTACK_DB_IMAGE_TAG` | MariaDB Docker image tag | `11` |
| `BOOKSTACK_PORT` | Host port | `6875` |
| `BOOKSTACK_APP_URL` | Full URL users access BookStack at | `http://localhost:6875` |
| `BOOKSTACK_APP_KEY` | Encryption key in the format `base64:...`, required | none |
| `BOOKSTACK_APP_LANG` | Default language | `de` |
| `BOOKSTACK_DEFAULT_DARK_MODE` | Enable dark mode by default | `false` |
| `BOOKSTACK_PUID` | Process user ID | `1000` |
| `BOOKSTACK_PGID` | Process group ID | `1000` |
| `BOOKSTACK_TZ` | Timezone | `Europe/Berlin` |

### Database Settings

| Variable | Description | Default |
| --- | --- | --- |
| `BOOKSTACK_DB_DATABASE` | Database name | `bookstack` |
| `BOOKSTACK_DB_USER` | Database user | `bookstack` |
| `BOOKSTACK_DB_PASSWORD` | Database user password, required | none |
| `BOOKSTACK_DB_ROOT_PASSWORD` | MariaDB root password, required | none |

### OIDC Settings (Keycloak)

The Compose file reads these variables. Add the ones you need to `.env.base`.

| Variable | Description | Default |
| --- | --- | --- |
| `BOOKSTACK_AUTH_METHOD` | Authentication method: `standard` (BookStack accounts) or `oidc` | `standard` |
| `BOOKSTACK_AUTH_AUTO_INITIATE` | Skip the login page and go straight to Keycloak | `false` |
| `BOOKSTACK_OIDC_NAME` | Display name on the login button | `Keycloak` |
| `BOOKSTACK_OIDC_CLIENT_ID` | Keycloak client ID | `bookstack` |
| `BOOKSTACK_OIDC_CLIENT_SECRET` | Keycloak client secret | empty |
| `BOOKSTACK_OIDC_ISSUER` | Keycloak issuer URL | empty |
| `BOOKSTACK_OIDC_USER_TO_GROUPS` | Map Keycloak groups to BookStack roles on login | `true` |
| `BOOKSTACK_OIDC_GROUPS_CLAIM` | Token claim that holds the groups | `groups` |
| `BOOKSTACK_OIDC_REMOVE_FROM_GROUPS` | Remove BookStack roles that have no matching group | `false` |

The Compose file also sets `OIDC_ISSUER_DISCOVER=true` (endpoints are read from the issuer), `OIDC_DISPLAY_NAME_CLAIMS=name` and `OIDC_END_SESSION_ENDPOINT=true` (logout also ends the Keycloak session).

## Sign-in with Keycloak

The realm `hugo` already contains the client `bookstack`: a confidential client with the redirect URI `http://localhost:6875/oidc/callback` and a mapper for the `groups` claim.

### Step 1: Set the client secret

Replace the placeholder `CHANGE_ME_bookstack_oidc_client_secret` of the client `bookstack` in `_docker/keycloak/realm-export.json/realm-export.json` before the first start of Keycloak, see the [start guide](../../../_docker/README.md#5-keycloak-realm). On a running Keycloak, open the admin console, select the realm `hugo`, go to **Clients** > `bookstack` > **Credentials** and copy or regenerate the **Client secret**.

### Step 2: Configure BookStack

Add to `.env.base`:

```bash
BOOKSTACK_AUTH_METHOD=oidc
BOOKSTACK_OIDC_CLIENT_SECRET=<client secret>
BOOKSTACK_OIDC_ISSUER=http://keycloak:7080/realms/hugo
```

The issuer uses the host name `keycloak`. Your browser needs the hosts entry `127.0.0.1 keycloak` from the start guide to follow the redirect.

### Step 3: Recreate BookStack

```bash
docker compose --env-file .env.base -f docker-compose.base.yml up -d bookstack
```

### Step 4: Verify

1. Open the BookStack login page
2. Click "Login with Keycloak"
3. Login with a user of the realm `hugo`
4. Verify the user is created in BookStack
5. Logout and verify the Keycloak session is terminated

## REST API

The BookStack REST API is enabled by default. Its documentation is available at `http://localhost:6875/api/docs`.

### Generating API Tokens

1. Login to BookStack as admin
2. Open your account settings (top-right menu)
3. Go to **API Tokens**
4. Click **Create Token**
5. Copy the **Token ID** and **Token Secret**

For the data ingestion, enter the two values as `BOOKSTACK_API_TOKEN_ID` and `BOOKSTACK_API_TOKEN_SECRET` in `_docker/.env.data-ingestion`.

### Testing the API

```bash
# List all books
curl -H "Authorization: Token <token_id>:<token_secret>" \
  http://localhost:6875/api/books

# Get a specific page
curl -H "Authorization: Token <token_id>:<token_secret>" \
  http://localhost:6875/api/pages/1

# Internal network access (from another container)
curl -H "Authorization: Token <token_id>:<token_secret>" \
  http://local-bookstack:80/api/books
```

## Troubleshooting

### Blank page or 500 error after start

**Cause**: `BOOKSTACK_APP_KEY` is not set, or it changed after data was written.

**Fix**: Set the key in `.env.base` and recreate the container. For existing data use the key that was set when the data was written.

### Database connection error (SQLSTATE[HY000] [2002])

**Cause**: The database is not ready or the password differs from the one the database was created with.

**Fix**: Check `docker logs local-bookstack-db`. MariaDB applies `BOOKSTACK_DB_PASSWORD` and `BOOKSTACK_DB_ROOT_PASSWORD` when the volume `hugo-community_bookstack-db-data` is created. To change them afterwards, delete the volume first (data loss).

### OIDC redirect mismatch

**Cause**: `BOOKSTACK_APP_URL` doesn't match the redirect URI of the client `bookstack` in Keycloak.

**Fix**: Ensure `BOOKSTACK_APP_URL` exactly matches the base URL you access BookStack at, and that the redirect URI in Keycloak is this URL followed by `/oidc/callback`.

### OIDC redirect loop

**Cause**: `BOOKSTACK_AUTH_AUTO_INITIATE=true` can cause loops if Keycloak isn't reachable.

**Fix**: Set `BOOKSTACK_AUTH_AUTO_INITIATE=false` so the login page is shown first.
