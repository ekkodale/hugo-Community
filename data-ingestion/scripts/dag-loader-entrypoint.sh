#!/bin/sh
# HUGO DAG loader entrypoint. Copies one source's DAGs into the shared
# /opt/airflow/dags volume at stack startup, then exits.
#   create   copy /dags/<source> -> /opt/airflow/dags/<source> (idempotent)
#   delete   remove /opt/airflow/dags/<source> (only this source's files)
# Source is baked in as DAG_SOURCE; falls back to the sole dir under the payload root.

set -eu

DAGS_ROOT="${DAGS_ROOT:-/opt/airflow/dags}"
PAYLOAD_ROOT="${PAYLOAD_ROOT:-/dags}"
SOURCE="${DAG_SOURCE:-}"

log() {
    printf '%s [dag-loader] [%s] %s\n' \
        "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "${SOURCE:-?}" "$*"
}

fail() {
    log "ERROR: $*"
    exit 1
}

# Resolve the data source baked into this image.
if [ -z "$SOURCE" ]; then
    SOURCE="$(ls "$PAYLOAD_ROOT" 2>/dev/null | head -n 1 || true)"
fi
[ -n "$SOURCE" ] || fail "no data source configured (set DAG_SOURCE)"

PAYLOAD_DIR="$PAYLOAD_ROOT/$SOURCE"
TARGET_DIR="$DAGS_ROOT/$SOURCE"

cmd="${1:-}"
case "$cmd" in
    create)
        log "create: start (payload=$PAYLOAD_DIR target=$TARGET_DIR)"
        [ -d "$PAYLOAD_DIR" ] || fail "payload directory missing: $PAYLOAD_DIR"

        mkdir -p "$DAGS_ROOT" || fail "could not create dags root: $DAGS_ROOT"

        # Idempotent: replace only our own subtree (mirrors the image, even across
        # renames/removals); other sources are untouched.
        rm -rf "$TARGET_DIR"
        mkdir -p "$TARGET_DIR"
        cp -a "$PAYLOAD_DIR/." "$TARGET_DIR/" || fail "copy failed: $PAYLOAD_DIR -> $TARGET_DIR"

        # Hand ownership to the Airflow user so the scheduler/dag-processor can read.
        if [ -n "${AIRFLOW_UID:-}" ]; then
            if chown -R "${AIRFLOW_UID}:0" "$TARGET_DIR" 2>/dev/null; then
                log "create: chowned $TARGET_DIR to ${AIRFLOW_UID}:0"
            else
                log "create: WARNING could not chown $TARGET_DIR (continuing)"
            fi
        fi

        file_count="$(find "$TARGET_DIR" -type f | wc -l | tr -d ' ')"
        log "create: done ($file_count files in $TARGET_DIR)"
        ;;
    delete)
        log "delete: start (target=$TARGET_DIR)"
        # Scoped: only ever remove our own source dir.
        if [ -d "$TARGET_DIR" ]; then
            rm -rf "$TARGET_DIR"
            log "delete: removed $TARGET_DIR"
        else
            log "delete: nothing to remove ($TARGET_DIR absent)"
        fi
        log "delete: done"
        ;;
    "")
        fail "no command given. Usage: <create|delete>"
        ;;
    *)
        fail "unknown command '$cmd'. Usage: <create|delete>"
        ;;
esac

exit 0
