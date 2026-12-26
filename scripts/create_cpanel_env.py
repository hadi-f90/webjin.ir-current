#!/usr/bin/env python3
"""Create a private production .env file for a cPanel application."""

import getpass
import os
import secrets
import sys
from pathlib import Path


def fail(message):
    print(f"Error: {message}", file=sys.stderr)
    raise SystemExit(1)


def require_value(prompt, default=None):
    while True:
        suffix = f" [{default}]" if default is not None else ""
        value = input(f"{prompt}{suffix}: ").strip()
        if not value and default is not None:
            value = default
        if not value:
            print("A value is required.")
            continue
        if "\x00" in value or "\n" in value or "\r" in value:
            print("Enter a single-line value.")
            continue
        if "${" in value:
            print("Do not use '${' in a value; dotenv expands that sequence.")
            continue
        return value


def quote_dotenv(value):
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def main():
    if len(sys.argv) != 3:
        fail(f"usage: {Path(sys.argv[0]).name} APPLICATION_ROOT DOCUMENT_ROOT")
    if not sys.stdin.isatty():
        fail("run this script from an interactive terminal so password input stays hidden.")

    try:
        app_root = Path(sys.argv[1]).resolve(strict=True)
        docroot = Path(sys.argv[2]).resolve(strict=True)
    except OSError as exc:
        fail(f"application root and document root must exist: {exc}")

    if not app_root.is_dir() or not docroot.is_dir():
        fail("application root and document root must both be directories.")
    if app_root == Path("/") or app_root == docroot:
        fail("refusing to use the filesystem root or document root as the application root.")
    if docroot in app_root.parents:
        fail("application root must be outside the public document root.")
    if app_root in docroot.parents:
        fail("document root must not be inside the application root.")

    env_path = app_root / ".env"
    if env_path.exists() or env_path.is_symlink():
        fail(f"{env_path} already exists; back it up and remove it explicitly before creating a replacement.")

    allowed_hosts = require_value(
        "Comma-separated production hostnames for DJANGO_ALLOWED_HOSTS"
    )
    hosts = [host.strip() for host in allowed_hosts.split(",") if host.strip()]
    if not hosts or any(
        "://" in host or "/" in host or "*" in host or any(char.isspace() for char in host)
        for host in hosts
    ):
        fail("enter bare hostnames only (no scheme, path, spaces, or wildcard).")
    allowed_hosts = ",".join(hosts)
    csrf_origins = ",".join(f"https://{host}" for host in hosts)

    database_name = require_value("MySQL database name")
    database_user = require_value("MySQL username")
    while True:
        database_password = getpass.getpass("MySQL password (input hidden): ")
        if not database_password:
            print("A password is required.")
            continue
        if any(char in database_password for char in ("\x00", "\n", "\r")):
            print("Enter a single-line password.")
            continue
        if "${" in database_password:
            print("Do not use '${' in the password; dotenv expands that sequence.")
            continue
        confirmation = getpass.getpass("Confirm MySQL password: ")
        if database_password != confirmation:
            print("Passwords do not match; try again.")
            continue
        break

    database_host = require_value("MySQL host", "127.0.0.1")
    while True:
        database_port = require_value("MySQL port", "3306")
        try:
            if 1 <= int(database_port) <= 65535:
                break
        except ValueError:
            pass
        print("Enter a port between 1 and 65535.")

    secret_key = secrets.token_urlsafe(64)
    entries = [
        ("DJANGO_SECRET_KEY", secret_key),
        ("DEBUG", "False"),
        ("DJANGO_ALLOWED_HOSTS", allowed_hosts),
        ("CSRF_TRUSTED_ORIGINS", csrf_origins),
        ("MYSQL_DATABASE", database_name),
        ("MYSQL_USER", database_user),
        ("MYSQL_PASSWORD", database_password),
        ("MYSQL_HOST", database_host),
        ("MYSQL_PORT", database_port),
    ]
    contents = (
        "# Production settings for this cPanel application.\n"
        "# Keep this file private and out of version control.\n"
        + "".join(f"{key}={quote_dotenv(value)}\n" for key, value in entries)
    )

    print(f"\nA new Django secret will be generated. Values will not be displayed.")
    if input(f"Create {env_path} with permissions 600? [y/N]: ").strip().lower() != "y":
        print("Cancelled; no file was created.")
        return

    try:
        descriptor = os.open(
            env_path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )
    except FileExistsError:
        fail(f"{env_path} already exists; refusing to overwrite it.")
    except OSError as exc:
        fail(f"could not create {env_path}: {exc}")

    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as env_file:
            env_file.write(contents)
            env_file.flush()
            os.fsync(env_file.fileno())
        os.chmod(env_path, 0o600)
    except OSError as exc:
        env_path.unlink(missing_ok=True)
        fail(f"could not securely finish writing {env_path}: {exc}")

    print(f"Created {env_path} with permissions 600.")
    print("The Django secret and MySQL password were not displayed.")


if __name__ == "__main__":
    main()
