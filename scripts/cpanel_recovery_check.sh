#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
    cat <<'EOF'
Usage:
  bash cpanel_recovery_check.sh [options]

Read-only by default. It checks DNS/HTTP, the supplied document root and app
root, .htaccess indicators, the Python executable, and likely log file paths.
It cannot inspect or change cPanel's domain-to-Passenger mapping.

Options:
  --domain DOMAIN             Domain to check (default: webjin.ir)
  --docroot PATH              Document root (default: "$HOME/public_html")
  --app-root PATH             Existing Django application root
  --python PATH               Virtualenv Python executable (not its directory)
  --expected-ip IPV4           Expected A/IPv4 address (default: 37.156.145.139)
  --offline                    Skip DNS and public HTTP checks
  --add-no-index               Append "Options -Indexes" after all safety checks
  --confirm-htaccess-valid     Required with --add-no-index after cPanel accepts
                               the existing .htaccess syntax
  -h, --help                   Show this help

It never edits or removes Passenger rules, changes cPanel settings, restarts
Passenger, changes environment variables, or accesses the database.
EOF
}

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 2
}

ok() {
    printf '[OK] %s\n' "$*"
}

warn() {
    printf '[CHECK] %s\n' "$*"
}

DOMAIN="${DOMAIN:-webjin.ir}"
DOCROOT="${DOCROOT:-${HOME:-}/public_html}"
APP_ROOT="${APP_ROOT:-}"
PYTHON="${PYTHON:-}"
EXPECTED_IP="${EXPECTED_IP:-37.156.145.139}"
OFFLINE=0
ADD_NO_INDEX=0
CONFIRM_HTACCESS_VALID=0
HTTP_TMP=""
TEMP_FILE=""

cleanup() {
    if [[ -n "$TEMP_FILE" && -e "$TEMP_FILE" ]]; then
        rm -f -- "$TEMP_FILE"
    fi
    if [[ -n "$HTTP_TMP" && -d "$HTTP_TMP" ]]; then
        rm -rf -- "$HTTP_TMP"
    fi
}
trap cleanup EXIT

while (($#)); do
    case "$1" in
        --domain)
            (($# >= 2)) || fail "--domain needs a value."
            DOMAIN="$2"
            shift 2
            ;;
        --docroot)
            (($# >= 2)) || fail "--docroot needs a value."
            DOCROOT="$2"
            shift 2
            ;;
        --app-root)
            (($# >= 2)) || fail "--app-root needs a value."
            APP_ROOT="$2"
            shift 2
            ;;
        --python)
            (($# >= 2)) || fail "--python needs a value."
            PYTHON="$2"
            shift 2
            ;;
        --expected-ip)
            (($# >= 2)) || fail "--expected-ip needs a value."
            EXPECTED_IP="$2"
            shift 2
            ;;
        --offline)
            OFFLINE=1
            shift
            ;;
        --add-no-index)
            ADD_NO_INDEX=1
            shift
            ;;
        --confirm-htaccess-valid)
            CONFIRM_HTACCESS_VALID=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            fail "unknown option: $1"
            ;;
    esac
done

[[ "$DOMAIN" =~ ^[A-Za-z0-9.-]+$ ]] || fail "invalid domain name."
[[ "$EXPECTED_IP" =~ ^[0-9.]+$ ]] || fail "expected IPv4 value is malformed."
[[ "$DOCROOT" == /* ]] || fail "--docroot must be an absolute path."
if [[ -n "$APP_ROOT" && "$APP_ROOT" != /* ]]; then
    fail "--app-root must be an absolute path."
fi

if ((ADD_NO_INDEX && !CONFIRM_HTACCESS_VALID)); then
    fail "--add-no-index requires --confirm-htaccess-valid. First have cPanel accept the existing .htaccess syntax."
fi

printf 'WebJin cPanel/Passenger recovery check\n'
printf 'Domain: %s\nDocument root: %s\n' "$DOMAIN" "$DOCROOT"
printf 'Mode: %s\n\n' "$([[ $ADD_NO_INDEX -eq 1 ]] && printf 'explicit index change requested' || printf 'read-only')"

DOCROOT_REAL=""
if [[ -d "$DOCROOT" ]]; then
    DOCROOT_REAL="$(cd -- "$DOCROOT" && pwd -P)"
    ok "Document root exists: $DOCROOT_REAL"
else
    warn "Document root is missing or inaccessible: $DOCROOT"
fi

HTACCESS=""
if [[ -n "$DOCROOT_REAL" ]]; then
    HTACCESS="$DOCROOT_REAL/.htaccess"
    if [[ -L "$HTACCESS" ]]; then
        warn ".htaccess is a symbolic link; refusing to inspect or modify it."
        HTACCESS=""
    elif [[ -f "$HTACCESS" ]]; then
        ok ".htaccess exists."
        LOCATION_LINES="$(awk '
            tolower($0) ~ /^[[:space:]]*location([[:space:]]|$)/ { printf "%s%s", separator, NR; separator=", " }
        ' "$HTACCESS")"
        if [[ -n "$LOCATION_LINES" ]]; then
            warn "Nginx-style 'location' directive found on .htaccess line(s): $LOCATION_LINES. Apache does not accept this directive in .htaccess."
            warn "Do not let this script remove it: inspect the whole block and restore the correct Passenger/Apache rules through cPanel or the host."
        else
            ok "No obvious Nginx-style 'location' directive found."
        fi

        PASSENGER_COUNT="$(grep -Eic '^[[:space:]]*Passenger[A-Za-z]+' "$HTACCESS" || true)"
        REWRITE_COUNT="$(grep -Eic '^[[:space:]]*Rewrite(Engine|Cond|Rule)[[:space:]]' "$HTACCESS" || true)"
        OPTIONS_INDEX_COUNT="$(grep -Eic '^[[:space:]]*Options[[:space:]].*(-Indexes|Indexes)' "$HTACCESS" || true)"
        printf '  Passenger directives: %s; rewrite directives: %s; index option lines: %s\n' \
            "$PASSENGER_COUNT" "$REWRITE_COUNT" "$OPTIONS_INDEX_COUNT"
        ((PASSENGER_COUNT > 0)) || warn "No Passenger directives are visible in this .htaccess. cPanel may manage mapping elsewhere; confirm Setup Python App."
        if grep -Eiq '^[[:space:]]*Options[[:space:]].*Indexes' "$HTACCESS" &&
            ! grep -Eiq '^[[:space:]]*Options[[:space:]].*-Indexes' "$HTACCESS"; then
            warn ".htaccess appears to enable Indexes."
        fi
    else
        warn ".htaccess is missing from the document root."
    fi

    if [[ -e "$DOCROOT_REAL/index.html" || -e "$DOCROOT_REAL/index.htm" ]]; then
        warn "A static index.html/index.htm exists in the document root and may take precedence or be served directly."
    fi
fi

if [[ -n "$APP_ROOT" ]]; then
    if [[ -d "$APP_ROOT" ]]; then
        APP_ROOT_REAL="$(cd -- "$APP_ROOT" && pwd -P)"
        ok "Application root exists: $APP_ROOT_REAL"
        for required_file in passenger_wsgi.py manage.py requirements.txt; do
            if [[ -f "$APP_ROOT_REAL/$required_file" ]]; then
                ok "Found $required_file."
            else
                warn "Missing $APP_ROOT_REAL/$required_file."
            fi
        done
        if [[ -f "$APP_ROOT_REAL/config/settings.py" ]]; then
            ok "Found config/settings.py."
        else
            warn "Missing config/settings.py."
        fi
    else
        warn "Application root is missing or inaccessible: $APP_ROOT"
    fi
else
    warn "Application root not supplied; pass --app-root with the existing cPanel Python application's configured path."
fi

if [[ -n "$PYTHON" ]]; then
    if [[ -f "$PYTHON" && -x "$PYTHON" ]]; then
        ok "Configured Python path is an executable file: $PYTHON"
        "$PYTHON" --version 2>&1 || warn "Could not run the selected Python executable."
    else
        warn "Python path is not an executable file (use the virtualenv's bin/python, not the environment directory): $PYTHON"
    fi
else
    warn "Python executable not supplied; verify cPanel's virtualenv path ends in bin/python."
fi

printf '\nLikely Passenger/application log locations (paths and timestamps only):\n'
LOG_CANDIDATES=(
    "${HOME:-}/logs"
    "${HOME:-}/logs/${DOMAIN}-php.error.log"
    "${HOME:-}/logs/${DOMAIN}-ssl_log"
    "${DOCROOT%/}/error_log"
)
if [[ -n "$APP_ROOT" ]]; then
    LOG_CANDIDATES+=("$APP_ROOT/stderr.log" "$APP_ROOT/logs")
fi
for candidate in "${LOG_CANDIDATES[@]}"; do
    if [[ -e "$candidate" ]]; then
        ls -ld --time-style=long-iso "$candidate" 2>/dev/null |
            awk '{print "  " $6 " " $7 " " $8}'
    fi
done
printf 'Check cPanel Metrics > Errors and the Python app/Passenger log for the full error; this script does not print log contents.\n'

if ((!OFFLINE)); then
    printf '\nDNS checks:\n'
    if command -v dig >/dev/null 2>&1; then
        A_RECORDS="$(dig +short A "$DOMAIN" 2>/dev/null | grep -E '^[0-9]+(\.[0-9]+){3}$' | sort -u || true)"
        WWW_CNAME="$(dig +short CNAME "www.$DOMAIN" 2>/dev/null | head -n 1 || true)"
    elif command -v getent >/dev/null 2>&1; then
        A_RECORDS="$(getent ahostsv4 "$DOMAIN" 2>/dev/null | awk '{print $1}' | sort -u || true)"
        WWW_CNAME=""
        warn "dig is unavailable; getent can test name resolution but cannot confirm the www CNAME record type."
    else
        A_RECORDS=""
        WWW_CNAME=""
        warn "Neither dig nor getent is installed; skipping DNS checks."
    fi
    if [[ -n "$A_RECORDS" ]]; then
        printf '  %s A/IPv4: %s\n' "$DOMAIN" "$(tr '\n' ' ' <<< "$A_RECORDS")"
        grep -Fxq -- "$EXPECTED_IP" <<< "$A_RECORDS" &&
            ok "$DOMAIN resolves to expected address $EXPECTED_IP." ||
            warn "$DOMAIN does not resolve to expected address $EXPECTED_IP."
    else
        warn "No IPv4 answer resolved for $DOMAIN."
    fi
    if [[ -n "$WWW_CNAME" ]]; then
        printf '  www.%s CNAME: %s\n' "$DOMAIN" "$WWW_CNAME"
    fi
    if command -v curl >/dev/null 2>&1; then
        HTTP_TMP="$(mktemp -d)"
        chmod 700 "$HTTP_TMP"
        for url in "https://$DOMAIN/" "https://www.$DOMAIN/" "http://$DOMAIN/" "http://www.$DOMAIN/"; do
            safe_name="${url#*://}"
            safe_name="${safe_name//\//_}"
            response="$(curl -sS -L --max-time 15 -o "$HTTP_TMP/$safe_name.body" \
                -w $'%{http_code}\n%{url_effective}' "$url" 2>"$HTTP_TMP/$safe_name.err" || true)"
            code="${response%%$'\n'*}"
            effective_url="${response#*$'\n'}"
            printf '  %s -> HTTP %s (%s)\n' "$url" "${code:-000}" "${effective_url:-no final URL}"
            if [[ -s "$HTTP_TMP/$safe_name.body" ]] &&
                grep -Eiq '<title>[[:space:]]*Index of /|<h1>[[:space:]]*Index of /' "$HTTP_TMP/$safe_name.body"; then
                warn "The response body appears to be an Apache directory listing: $url"
            fi
        done
    else
        warn "curl is unavailable; skipping HTTP checks."
    fi
else
    printf '\nDNS and HTTP checks skipped (--offline).\n'
fi

if ((ADD_NO_INDEX)); then
    [[ "$DOCROOT_REAL" != "/" ]] || fail "refusing to modify filesystem root."
    [[ -n "$DOCROOT_REAL" && -f "$HTACCESS" ]] || fail "cannot safely edit: document root or regular .htaccess is unavailable."
    if awk 'tolower($0) ~ /^[[:space:]]*location([[:space:]]|$)/ { found=1 } END { exit !found }' "$HTACCESS"; then
        fail "refusing to edit: remove/review the invalid Nginx-style location block and have cPanel accept the current .htaccess first."
    fi
    if grep -Eiq '^[[:space:]]*Options[[:space:]].*-Indexes([[:space:]]|$)' "$HTACCESS"; then
        ok "Options -Indexes is already present; no edit needed."
    else
        BACKUP_DIR="${HOME:-}/backups/webjin-htaccess"
        [[ -n "${HOME:-}" && "$BACKUP_DIR" == /* ]] || fail "HOME is not set; cannot choose a private backup path."
        HOME_REAL="$(cd -- "$HOME" 2>/dev/null && pwd -P)" || fail "HOME directory is inaccessible."
        case "$DOCROOT_REAL/" in
            "$HOME_REAL/"*)
                ;;
            *)
                fail "refusing to modify a document root outside HOME."
                ;;
        esac
        mkdir -p -- "$BACKUP_DIR"
        chmod 700 "$BACKUP_DIR"
        BACKUP_DIR_REAL="$(cd -- "$BACKUP_DIR" && pwd -P)"
        case "$BACKUP_DIR_REAL/" in
            "$DOCROOT_REAL/"*)
                fail "refusing to put the .htaccess backup inside the public document root."
                ;;
        esac
        BACKUP_FILE="$BACKUP_DIR_REAL/htaccess-before-indexes-$(date +%Y%m%d-%H%M%S).bak"
        cp -p -- "$HTACCESS" "$BACKUP_FILE"
        chmod 600 "$BACKUP_FILE"
        TEMP_FILE="$(mktemp "$DOCROOT_REAL/.htaccess.new.XXXXXX")"
        cat -- "$HTACCESS" > "$TEMP_FILE"
        printf '\nOptions -Indexes\n' >> "$TEMP_FILE"
        chmod --reference="$HTACCESS" "$TEMP_FILE" 2>/dev/null || chmod 644 "$TEMP_FILE"
        mv -f -- "$TEMP_FILE" "$HTACCESS"
        TEMP_FILE=""
        ok "Added Options -Indexes. Original preserved at $BACKUP_FILE."
        warn "Use cPanel's Indexes control or host support to validate the edited .htaccess; no Passenger restart was requested."
    fi
fi

printf '\nManual cPanel checks still required:\n'
printf '  1. Domains: confirm %s maps to the intended document root.\n' "$DOMAIN"
printf '  2. Setup Python App: confirm the existing app is mapped to / for this domain; do not remove/recreate it just to test.\n'
printf '  3. Confirm its application root, Python version, virtualenv, and startup file passenger_wsgi.py.\n'
printf '  4. After .htaccess syntax is valid, restart that same app using cPanel and inspect its error log.\n'
printf '  5. Confirm public_html no longer lists files and the homepage/detail URLs load.\n'
printf '\nThis script is diagnostic; cPanel owns the domain-to-Passenger mapping and may need to repair it.\n'
