# WebJin installation and upgrade guide

This guide updates an **existing cPanel/Passenger installation** without
changing its domain mapping, MySQL database, environment variables, or uploaded
files. It uses a release archive built from a clean, committed Git revision.
Do not upload an archive into `public_html` or another publicly served folder.

The repository confirms that WebJin uses Python 3.12+, Django 6.0.3,
Passenger/WSGI, MySQL in production, and `DEBUG=False` for the production
database and security settings. The deployment record says the host previously
used a manual cPanel transfer because Git was unavailable; prefer this
archive-based process unless the host's current capabilities have changed. A
past record showed Python 3.13.5, but verify the selected runtime again. Exact
cPanel paths, environment-variable source, and Passenger restart behavior are
host-specific; read them from the existing Python application configuration
instead of guessing.

## Optional: populate a newly created cPanel Python app without migrations

Create the Python application in cPanel first; a shell script cannot create or
map an app in cPanel. Use a new application root outside `public_html`, select
the supported Python version, and record the exact virtualenv executable,
application root, and document root. Keep the live domain mapped to the current
working app until the new app has passed its smoke checks; use a staging
subdomain if available.

Create the new app's protected production environment before running the script.
For SSH setup, put it at `<application-root>/.env` unless the cPanel variables
are also available in that SSH session. Use the exact `DJANGO_SECRET_KEY`
variable name; the release archive intentionally excludes `.env`. The
environment must point to a database whose existing schema is compatible with
this code.

To create it interactively on the server, upload `scripts/create_cpanel_env.py`
and its `create_cpanel_env.py.sha256` sidecar to the private incoming directory.
Run the script using the exact Python path shown by cPanel; it prompts for the
production hosts and MySQL connection, hides and confirms the database password,
generates a new Django secret, refuses to overwrite an existing `.env`, and
writes the file with mode `600` without printing secret values. Run it before
the app setup script, using the same application root, document root, and
virtualenv paths. It refuses values containing literal `${` because
`python-dotenv` expands that syntax.

Review the app's host and database settings before continuing. The new secret
is unique to this app; changing a secret used by a running app can invalidate
existing signed sessions and tokens.

The setup script deliberately does **not** run `migrate` or `makemigrations`;
it will not create or alter database tables. If the release needs schema
changes, do not switch traffic to it until those changes are separately
reviewed and applied through the normal backed-up migration procedure.

Build the release using step 2 below. Upload these files to a private incoming
directory outside the document root:

1. `webjin-release-<commit>.tar.gz` and its `.sha256` sidecar.
2. `create_cpanel_env.py` and `create_cpanel_env.py.sha256`.
3. `prepare_new_cpanel_app.sh` and `prepare_new_cpanel_app.sh.sha256`.

Then set the paths reported by cPanel, verify each checksum, create `.env`,
and run the app setup:

```bash
INCOMING="$HOME/webjin-deploy"
APP_ROOT=/path/from/cpanel/to/the/new/application
PYTHON=/path/from/cpanel/to/the/new/virtualenv/bin/python
DOCROOT=/home/ACCOUNT/public_html
RELEASE="$INCOMING/webjin-release-<commit>.tar.gz"

cd "$INCOMING"
sha256sum -c "$(basename -- "$RELEASE").sha256"
sha256sum -c create_cpanel_env.py.sha256
sha256sum -c prepare_new_cpanel_app.sh.sha256
chmod 700 create_cpanel_env.py prepare_new_cpanel_app.sh
"$PYTHON" "$INCOMING/create_cpanel_env.py" "$APP_ROOT" "$DOCROOT"
bash "$INCOMING/prepare_new_cpanel_app.sh" "$RELEASE" "$APP_ROOT" "$PYTHON" "$DOCROOT"
```

The script verifies the Python WSGI standard library and archive checksum,
saves a code-only snapshot of the new app root, installs the pinned
requirements, copies the release into the app root without deleting unrelated
files, checks production settings, runs `check --deploy`, collects static files
into Django's configured `STATIC_ROOT` (normally `staticfiles/`), and requests
a Passenger restart. It preserves `.env`, the database, media, and existing
`staticfiles/` during the code copy. Its default snapshot directory is
`$HOME/backups/webjin-new-app-code`; set `CODE_BACKUP_DIR` to another private
location outside both the application and document roots if needed.

The setup requires the SSH shell to have the same production environment as
Passenger, including the database settings. A runtime `wsgiref` import failure
stops the script before it installs or copies the release; contact the host to
repair that Python environment rather than copying or patching standard-library
files. Static collection does not configure Apache aliases or cPanel domain
mapping; keep using WhiteNoise or configure static serving through the host's
supported controls. After setup, test the staging app, static assets, and logs
before changing any live-domain mapping.

## 1. Record the current host configuration

In cPanel's **Setup Python App** (or the equivalent hosting panel), record:

- The existing application root and domain/URI mapping.
- The Python version and virtual-environment path.
- The WSGI startup file. This project provides `passenger_wsgi.py`.
- Where production environment variables are set: cPanel, a protected `.env`,
  or both.
- The MySQL database name, user, host, and port. Do not copy the password into
  this guide, a terminal command, or the release archive.

Do not create a second app, change the existing mapping, or point the running
app at a different database as part of this update. Keep the application root
outside the public document root. If this is not how the existing host is
configured, stop and resolve that with the host administrator before uploading
application files.

## 2. Prepare and package the release locally

On the development machine, open the repository and ensure the exact revision
to deploy has been committed. The packaging script deliberately refuses a
dirty worktree and packages `HEAD`, not uncommitted local edits.

```bash
cd /path/to/webjin.ir-current
git status --short --branch
git log -1 --oneline
.venv/bin/python manage.py test
```

After committing the intended release, run:

```bash
bash scripts/build_release_bundle.sh
```

The script prints the archive path, SHA-256 checksum, and commit. By default it
creates `webjin-release-<commit>.tar.gz` and its `.sha256` file next to the
repository, not inside it. It excludes generated `staticfiles/`, local
environment files, SQLite databases, virtual environments, and uploaded media.
Static files are regenerated on the server. Never add `.env`, database dumps,
or media to the archive.

Run the package script from the release commit you intend to deploy. If the
worktree is dirty, commit or deliberately discard those changes first; do not
weaken the clean-tree check to deploy unreviewed state.

## 3. Back up production data before touching application files

Use cPanel's database backup/export facility or SSH with `mysqldump`. The dump
must be stored outside the public document root with private permissions:

```bash
umask 077
mkdir -p "$HOME/backups/webjin"
chmod 700 "$HOME/backups/webjin"
STAMP=$(date +%Y%m%d-%H%M%S)
mysqldump --default-character-set=utf8mb4 --single-transaction \
  -h DB_HOST -P DB_PORT -u DB_USER -p DB_NAME \
  > "$HOME/backups/webjin/mysql-before-$STAMP.sql"
test -s "$HOME/backups/webjin/mysql-before-$STAMP.sql"
```

Replace the uppercase placeholders with the values from the host panel. `-p`
prompts for the password; do not append the password to the command. If
`mysqldump` is unavailable, export the same production database through the
host's database tool and confirm that the backup is non-empty.

Also back up user-uploaded files if either location exists:

- Public uploads: `<application-root>/media/`
- Private website images: the sibling directory
  `<application-root-parent>/webjin_private_media/`

Keep all backups outside the web root and restrict access. `staticfiles/` is
generated and will be rebuilt; it is not a substitute for backing up user data.
Record the current applied migrations with the Django environment used by the
app:

```bash
cd /path/to/current/application
/path/to/current/virtualenv/bin/python manage.py showmigrations --plan
```

## 4. Upload the release files

Create a private incoming directory outside the web root, for example
`$HOME/webjin-deploy`, and upload these four files there using cPanel File
Manager or SFTP:

1. `webjin-release-<commit>.tar.gz`
2. `webjin-release-<commit>.tar.gz.sha256`
3. `scripts/deploy_release.sh`
4. `deploy_release.sh.sha256`

Do not upload `.env`, database dumps, media, or the local virtual environment.
The deployment script is uploaded separately so the first upgrade can use it
even when the old server copy does not yet contain the script.

## 5. Deploy through the existing Passenger app

Log in over SSH as the same unprivileged account that owns/runs the app. Set
these paths to the values recorded in step 1:

```bash
APP_ROOT=/path/from/cpanel/to/the/existing/application
PYTHON=/path/from/cpanel/to/the/existing/virtualenv/bin/python
INCOMING="$HOME/webjin-deploy"
CODE_BACKUP_DIR="$HOME/backups/webjin-code"
```

`PYTHON` must name the **Python executable file**, not the virtualenv directory.
For cPanel, the interpreter usually lives at
`/home/<account>/virtualenv/<application-name>/<python-version>/bin/python`.
For example, if cPanel shows `/home/dirwebir/virtualenv/redirect/3.12/` as the
environment directory, use
`/home/dirwebir/virtualenv/redirect/3.12/bin/python`.

Make sure the Django management commands run with the same production
environment as Passenger. The project reads a protected `<application-root>/.env`
when present, but environment variables set only in cPanel may not be inherited
by an SSH shell; use the host's supported terminal/environment method in that
case. Required production settings include `DEBUG=False`,
`DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and the
`MYSQL_*` settings. Never print or paste the secret values into a ticket or
guide.

Check the uploaded archive and deployment-script checksums and run the guarded
updater only after both database and media backups have been verified. After
changing the deployment script, build a fresh release and upload its new script
and checksum sidecar together; do not run an older uploaded copy:

```bash
cd "$INCOMING"
sha256sum -c webjin-release-<commit>.tar.gz.sha256
sha256sum -c deploy_release.sh.sha256
chmod 700 deploy_release.sh
export BACKUP_CONFIRMED=1
export CODE_BACKUP_DIR="$CODE_BACKUP_DIR"
export PYTHON="$PYTHON"
bash "$INCOMING/deploy_release.sh" \
  "$INCOMING/webjin-release-<commit>.tar.gz" "$APP_ROOT"
```

The two `export` lines are required even after you have made the backups: they
explicitly confirm the backup check to the script and choose where its private
code snapshot is stored. The deployment command by itself does not carry those
settings into the script. You may run the exports and deployment command again
in the same SSH session after the error; no backup or upload needs to be
repeated if you already verified them.

The updater verifies the checksum and archive paths, saves a code-only
pre-deploy snapshot in `CODE_BACKUP_DIR`, overlays the release without deleting
host files or persistent data, installs the pinned requirements, runs
an explicit `DEBUG=False`/MySQL settings guard, runs `check --deploy`, applies
migrations, collects static files, and requests a Passenger restart at
`tmp/restart.txt`. The production guard intentionally refuses to migrate if
the app environment still selects SQLite or enables `DEBUG`; correct the
existing app's environment first. The `BACKUP_CONFIRMED=1` guard is a reminder,
not a backup check: do not set it until the backups above exist.

The updater intentionally does not delete files missing from the new archive.
This avoids deleting host-specific files or user data. If a release removes or
renames a source file, remove the specific obsolete file only after the new
release is working and its usage has been checked.

If requirements installation, a Django check, migration, or static collection
fails, the script stops and does not request a restart. Read the error and the
Passenger/Python logs; do not repeatedly rerun migrations without understanding
the failure. The code on disk may already have been overlaid, so restore the
code snapshot or re-run a known-good release before restarting if recovery is
needed.

## 6. Verify the live release

After the restart request, wait for Passenger to finish starting and verify:

1. The homepage and a website detail page load over HTTPS.
2. Static CSS, JavaScript, and images load without 404s or console errors.
3. Captcha, registration/login, contact form, and user-facing forms behave
   normally.
4. The staff dashboard opens for a staff account and remains unavailable to
   anonymous visitors.
5. Uploaded media still appears, and production data is present.
6. Passenger's application log has no import, database, or startup errors.

If the host does not honor `tmp/restart.txt`, use the restart action for this
same Python app in cPanel. Do not change the app mapping to force a restart.
Keep the database and media backups until these checks pass.

## 7. Roll back if the new code does not work

Use the code-only snapshot created by the updater. Extract it to a temporary
directory, then overlay its files back onto the same application root; preserve
`.env`, database files, `media/`, `staticfiles/`, and the private media
directory. Reinstall the requirements from the restored `requirements.txt`,
then request a Passenger restart and repeat the smoke checks.

```bash
APP_ROOT=/path/to/the/existing/application
PYTHON=/path/to/the/existing/virtualenv/bin/python
CODE_BACKUP=/path/to/private/backups/webjin-code-before-TIMESTAMP.tar.gz
ROLLBACK_STAGE=$(mktemp -d)
tar -xzf "$CODE_BACKUP" -C "$ROLLBACK_STAGE" --no-same-owner
cp -a "$ROLLBACK_STAGE/." "$APP_ROOT/"
rm -rf "$ROLLBACK_STAGE"
cd "$APP_ROOT"
"$PYTHON" -m pip install -r requirements.txt
"$PYTHON" manage.py check --deploy
mkdir -p tmp
touch tmp/restart.txt
```

If any command fails, stop and inspect the error before restarting. The
code-only snapshot intentionally excludes `.env`, uploaded files, the database,
the virtual environment, and generated static files.

Restore the MySQL dump only if the release applied a destructive or otherwise
incompatible schema migration and the rollback requires it. Restoring a full
database discards writes made after that dump; put the site into maintenance
mode first and coordinate the restore with the data owner. Do not use
`migrate --run-syncdb` on production.

## 8. Routine release checklist

- [ ] Release is committed and tests pass locally.
- [ ] Local package and SHA-256 sidecar were built from the intended commit.
- [ ] Production MySQL dump and any existing public/private uploads are backed
      up outside the web root.
- [ ] Existing app root, Python environment, WSGI entry point, and environment
      source were confirmed in the host panel.
- [ ] The uploaded archive checksum matches.
- [ ] The guarded updater completed successfully and Passenger restarted.
- [ ] HTTPS, static assets, forms, dashboard, media, and logs were smoke-checked.
- [ ] Backups remain available until release acceptance.
