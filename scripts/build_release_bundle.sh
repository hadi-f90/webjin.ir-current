#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"

if ! git -C "$REPO_ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Error: script must be inside a Git worktree." >&2
    exit 1
fi

if [[ -n "$(git -C "$REPO_ROOT" status --porcelain --untracked-files=normal)" ]]; then
    echo "Error: commit or remove all uncommitted/untracked files before packaging." >&2
    exit 1
fi

if git -C "$REPO_ROOT" ls-files --error-unmatch \
    .env db.sqlite3 media private_media .venv >/dev/null 2>&1; then
    echo "Error: a local secret or persistent-data path is tracked by Git." >&2
    exit 1
fi

for command_name in git tar gzip sha256sum; do
    if ! command -v "$command_name" >/dev/null 2>&1; then
        echo "Error: required command not found: $command_name" >&2
        exit 1
    fi
done

COMMIT="$(git -C "$REPO_ROOT" rev-parse --short=12 HEAD)"
OUTPUT_PATH="${1:-"$REPO_ROOT/../webjin-release-$COMMIT.tar.gz"}"
OUTPUT_DIR="$(dirname -- "$OUTPUT_PATH")"
OUTPUT_NAME="$(basename -- "$OUTPUT_PATH")"
mkdir -p -- "$OUTPUT_DIR"
OUTPUT_DIR="$(cd -- "$OUTPUT_DIR" && pwd -P)"
OUTPUT_PATH="$OUTPUT_DIR/$OUTPUT_NAME"

case "$OUTPUT_PATH" in
    "$REPO_ROOT"/*)
        echo "Error: release archives must be written outside the repository." >&2
        exit 1
        ;;
esac

STAGE_DIR="$(mktemp -d)"
trap 'rm -rf -- "$STAGE_DIR"' EXIT

git -C "$REPO_ROOT" archive --format=tar HEAD | tar -xf - -C "$STAGE_DIR"

# Generated output and persistent data must come from the server, not Git.
rm -rf -- \
    "$STAGE_DIR/staticfiles" \
    "$STAGE_DIR/media" \
    "$STAGE_DIR/private_media" \
    "$STAGE_DIR/.venv" \
    "$STAGE_DIR/db.sqlite3" \
    "$STAGE_DIR/.env"

for required_path in manage.py requirements.txt passenger_wsgi.py config/settings.py; do
    if [[ ! -f "$STAGE_DIR/$required_path" ]]; then
        echo "Error: required release file is missing: $required_path" >&2
        exit 1
    fi
done

tar -czf "$OUTPUT_PATH" -C "$STAGE_DIR" .
(
    cd -- "$OUTPUT_DIR"
    sha256sum "$OUTPUT_NAME" > "$OUTPUT_NAME.sha256"
    (
        cd -- "$REPO_ROOT/scripts"
        sha256sum deploy_release.sh > "$OUTPUT_DIR/deploy_release.sh.sha256"
        sha256sum prepare_new_cpanel_app.sh > "$OUTPUT_DIR/prepare_new_cpanel_app.sh.sha256"
        sha256sum create_cpanel_env.py > "$OUTPUT_DIR/create_cpanel_env.py.sha256"
    )
)

printf 'Release commit: %s\nArchive: %s\nArchive checksum: %s.sha256\nDeployment script checksum: %s/deploy_release.sh.sha256\nNew-app setup script checksum: %s/prepare_new_cpanel_app.sh.sha256\nEnvironment script checksum: %s/create_cpanel_env.py.sha256\n' \
    "$COMMIT" "$OUTPUT_PATH" "$OUTPUT_PATH" "$OUTPUT_DIR" "$OUTPUT_DIR" "$OUTPUT_DIR"
