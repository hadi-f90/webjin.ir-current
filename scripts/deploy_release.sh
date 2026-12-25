#!/usr/bin/env bash
set -Eeuo pipefail

fail() {
    echo "Error: $*" >&2
    exit 1
}

if [[ $# -ne 2 ]]; then
    fail "usage: BACKUP_CONFIRMED=1 CODE_BACKUP_DIR=/private/path PYTHON=/venv/bin/python $0 RELEASE.tar.gz APPLICATION_ROOT"
fi

[[ "${BACKUP_CONFIRMED:-}" == "1" ]] || \
    fail "required: export BACKUP_CONFIRMED=1 after verifying the database and media backups."
[[ -n "${CODE_BACKUP_DIR:-}" ]] || \
    fail "required: set CODE_BACKUP_DIR to a private backup directory outside the application root and web root."

BUNDLE="$(realpath -- "$1")"
[[ -f "$BUNDLE" ]] || fail "release archive not found: $BUNDLE"
APP_ROOT="$(cd -- "$2" 2>/dev/null && pwd -P)" || \
    fail "application root does not exist: $2"
[[ "$APP_ROOT" != "/" ]] || fail "refusing to deploy to filesystem root."
[[ -f "$APP_ROOT/manage.py" ]] || fail "manage.py not found in application root."
[[ -f "$APP_ROOT/requirements.txt" ]] || fail "requirements.txt not found in application root."

CODE_BACKUP_DIR="$(mkdir -p -- "$CODE_BACKUP_DIR" && cd -- "$CODE_BACKUP_DIR" && pwd -P)"
chmod 700 "$CODE_BACKUP_DIR"
case "$CODE_BACKUP_DIR/" in
    "$APP_ROOT/"*)
        fail "CODE_BACKUP_DIR must be outside the application root."
        ;;
esac

PYTHON="${PYTHON:-$APP_ROOT/.venv/bin/python}"
[[ -f "$PYTHON" && -x "$PYTHON" ]] || \
    fail "PYTHON must point to an executable Python file, not a directory: $PYTHON (for cPanel, use the app virtualenv's bin/python path)."

for command_name in realpath tar sha256sum cp; do
    command -v "$command_name" >/dev/null 2>&1 || fail "required command not found: $command_name"
done

CHECKSUM_FILE="$BUNDLE.sha256"
[[ -f "$CHECKSUM_FILE" ]] || fail "checksum sidecar not found: $CHECKSUM_FILE"
(
    cd -- "$(dirname -- "$BUNDLE")"
    sha256sum --check "$(basename -- "$CHECKSUM_FILE")"
)

WORK_DIR="$(mktemp -d)"
trap 'rm -rf -- "$WORK_DIR"' EXIT
ARCHIVE_LIST="$WORK_DIR/archive.list"
tar -tzf "$BUNDLE" > "$ARCHIVE_LIST" || fail "release archive is invalid."
while IFS= read -r archive_path; do
    case "$archive_path" in
        /*|..|../*|*/../*|*/..)
            fail "unsafe path in release archive: $archive_path"
            ;;
    esac
done < "$ARCHIVE_LIST"

if tar -tvzf "$BUNDLE" | grep -Eq '^[lh]'; then
    fail "release archive contains a link; rebuild it with scripts/build_release_bundle.sh."
fi

STAGE_DIR="$WORK_DIR/release"
mkdir -p "$STAGE_DIR"
tar -xzf "$BUNDLE" -C "$STAGE_DIR" --no-same-owner --no-same-permissions

for required_path in manage.py requirements.txt passenger_wsgi.py config/settings.py; do
    [[ -f "$STAGE_DIR/$required_path" ]] || \
        fail "required release file is missing: $required_path"
done

STAMP="$(date +%Y%m%d-%H%M%S)"
CODE_BACKUP="$CODE_BACKUP_DIR/webjin-code-before-$STAMP.tar.gz"
tar -czf "$CODE_BACKUP" -C "$APP_ROOT" \
    --exclude=.env \
    --exclude=.git \
    --exclude=.venv \
    --exclude=db.sqlite3 \
    --exclude=media \
    --exclude=private_media \
    --exclude=staticfiles \
    --exclude=tmp \
    --exclude='*.log' \
    .
chmod 600 "$CODE_BACKUP"
echo "Code-only snapshot saved: $CODE_BACKUP"

"$PYTHON" -m pip install -r "$STAGE_DIR/requirements.txt"
cp -a -- "$STAGE_DIR/." "$APP_ROOT/"

cd -- "$APP_ROOT"
"$PYTHON" manage.py shell -c \
    '
from django.conf import settings
from django.db import connection

if settings.DEBUG:
    raise SystemExit("Refusing production deployment while DEBUG is enabled.")
if connection.vendor != "mysql":
    raise SystemExit("Refusing production deployment unless the configured database is MySQL.")
print("Production settings verified: DEBUG=False and MySQL.")
'
"$PYTHON" manage.py check --deploy
"$PYTHON" manage.py migrate --noinput
"$PYTHON" manage.py collectstatic --noinput

mkdir -p -- "$APP_ROOT/tmp"
touch "$APP_ROOT/tmp/restart.txt"
echo "Deployment commands completed. Check the live site and Passenger logs."
