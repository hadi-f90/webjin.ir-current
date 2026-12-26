#!/usr/bin/env bash
set -Eeuo pipefail

fail() {
    echo "Error: $*" >&2
    exit 1
}

if [[ $# -ne 4 ]]; then
    fail "usage: $0 RELEASE.tar.gz APPLICATION_ROOT PYTHON_EXECUTABLE DOCUMENT_ROOT"
fi

for command_name in realpath tar sha256sum cp grep mktemp chmod date mkdir touch; do
    command -v "$command_name" >/dev/null 2>&1 || fail "required command not found: $command_name"
done

BUNDLE="$(realpath -e -- "$1" 2>/dev/null)" || fail "release archive does not exist: $1"
[[ -f "$BUNDLE" ]] || fail "release archive not found: $BUNDLE"
APP_ROOT="$(cd -- "$2" 2>/dev/null && pwd -P)" || \
    fail "application root does not exist: $2"
[[ "$APP_ROOT" != "/" ]] || fail "refusing to use the filesystem root as the application root."
DOCROOT="$(cd -- "$4" 2>/dev/null && pwd -P)" || \
    fail "document root does not exist: $4"
PYTHON="$3"
[[ "$PYTHON" = /* ]] || fail "PYTHON must be the absolute path shown by cPanel."
[[ -f "$PYTHON" && -x "$PYTHON" ]] || \
    fail "PYTHON must point to an executable file, not a virtualenv directory: $PYTHON"

case "$APP_ROOT/" in
    "$DOCROOT/"*)
        fail "application root must be outside the public document root."
        ;;
esac
case "$DOCROOT/" in
    "$APP_ROOT/"*)
        fail "document root must not be inside the application root."
        ;;
esac

# Preserve CloudLinux's virtualenv path; its wrapper uses that path to identify the app.
"$PYTHON" -c 'from wsgiref.handlers import SimpleHandler' || \
    fail "the selected Python runtime cannot import wsgiref.handlers; ask the host to repair its Python runtime before setup."
"$PYTHON" -m pip --version >/dev/null || \
    fail "pip is unavailable in the selected Python environment."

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
    normalized_path="${archive_path#./}"
    case "$normalized_path" in
        /*|..|../*|*/../*|*/..)
            fail "unsafe path in release archive: $archive_path"
            ;;
        .env|*/.env|db.sqlite3|*/db.sqlite3|media|media/*|*/media|*/media/*|private_media|private_media/*|*/private_media|*/private_media/*|staticfiles|staticfiles/*|*/staticfiles|*/staticfiles/*|.venv|.venv/*|*/.venv|*/.venv/*)
            fail "release archive contains host-specific or generated data: $archive_path"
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

[[ -n "${HOME:-}" ]] || fail "HOME is not set; set CODE_BACKUP_DIR to a private backup directory."
CODE_BACKUP_DIR="${CODE_BACKUP_DIR:-$HOME/backups/webjin-new-app-code}"
CODE_BACKUP_DIR="$(realpath -m -- "$CODE_BACKUP_DIR")"
case "$CODE_BACKUP_DIR/" in
    "$APP_ROOT/"*|"$DOCROOT/"*)
        fail "CODE_BACKUP_DIR must be outside both the application root and document root."
        ;;
esac
mkdir -p -- "$CODE_BACKUP_DIR"
CODE_BACKUP_DIR="$(cd -- "$CODE_BACKUP_DIR" && pwd -P)"
chmod 700 "$CODE_BACKUP_DIR"
case "$CODE_BACKUP_DIR/" in
    "$APP_ROOT/"*|"$DOCROOT/"*)
        fail "CODE_BACKUP_DIR must be outside both the application root and document root."
        ;;
esac

STAMP="$(LC_ALL=C date +%Y%m%d-%H%M%S)-$$"
CODE_BACKUP="$CODE_BACKUP_DIR/webjin-app-before-$STAMP.tar.gz"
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
echo "Pre-setup code snapshot saved: $CODE_BACKUP"

"$PYTHON" -m pip install -r "$STAGE_DIR/requirements.txt"
"$PYTHON" -c '
import os
import sys
from dotenv import load_dotenv

load_dotenv(sys.argv[1], override=True)
if not (os.environ.get("DJANGO_SECRET_KEY") or "").strip():
    raise SystemExit(
        "DJANGO_SECRET_KEY is unavailable. Set it in the SSH environment or "
        "in the new application root .env file before setup."
    )
' "$APP_ROOT/.env"
cp -a -- "$STAGE_DIR/." "$APP_ROOT/"

cd -- "$APP_ROOT"
"$PYTHON" manage.py shell -c \
    '
from django.conf import settings
from django.db import connection

if settings.DEBUG:
    raise SystemExit("Refusing production setup while DEBUG is enabled.")
if connection.vendor != "mysql":
    raise SystemExit("Refusing production setup unless the configured database is MySQL.")
print("Production settings verified: DEBUG=False and MySQL.")
'
"$PYTHON" manage.py check --deploy
"$PYTHON" manage.py collectstatic --noinput

mkdir -p -- "$APP_ROOT/tmp"
touch "$APP_ROOT/tmp/restart.txt"
echo "Setup completed. No migrations were run. Verify the app and Passenger logs."
