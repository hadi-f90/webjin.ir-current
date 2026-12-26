# cPanel/Passenger outage recovery

Use this checklist when the domain starts showing a directory listing or
returns errors after changing Python applications in cPanel. The provided
`scripts/cpanel_recovery_check.sh` is read-only unless both explicit
index-change flags are supplied. It cannot change cPanel's domain mapping,
repair unknown Apache configuration, restart Passenger, or access the database.

## What the current evidence means

- cPanel's Apache validation rejected the `.htaccess` directive `location`.
  `location` is Nginx syntax, not an Apache `.htaccess` directive. Until that
  syntax error is resolved, cPanel tools that update `.htaccess` can fail.
- DNS for `webjin.ir` was reported as an A record to `37.156.145.139`, and
  `www.webjin.ir` as a CNAME to `webjin.ir`. The script can check current
  resolution, but DNS does not prove that the correct cPanel application is
  mapped to the domain.
- The script does not infer that the removed Python app was disposable. Keep
  using the one remaining app only if its domain mapping, application root,
  runtime, virtualenv, and WSGI startup file are confirmed in cPanel.

## 1. Run the diagnostic

Upload this script from the repository to a private directory outside
`public_html`, or run it over SSH from the repository checkout. Use the actual
application root shown in cPanel:

```bash
bash cpanel_recovery_check.sh \
  --domain webjin.ir \
  --docroot /home/dirwebir/public_html \
  --app-root /home/dirwebir/PATH_SHOWN_IN_SETUP_PYTHON_APP \
  --python /home/dirwebir/virtualenv/APP_NAME/PYTHON_VERSION/bin/python \
  --expected-ip 37.156.145.139
```

Replace both path placeholders with cPanel's actual values. `--python` must be
the executable `bin/python` file, not the virtualenv directory. The diagnostic
checks DNS and makes unauthenticated GET requests to the `http`/`https` root
URLs; those requests may appear in normal access logs. It does not read or
print `.env` values or log contents.

For a filesystem-only check without DNS or HTTP requests, add `--offline`.

## 2. Protect the document root and back up configuration

In cPanel's **Indexes** control, disable indexes only after the `.htaccess`
syntax has been corrected and cPanel accepts it. Before editing `.htaccess`,
save a copy outside `public_html`. Do not delete the whole file: it may contain
Passenger and rewrite directives needed to run Django.

The diagnostic reports line numbers for obvious Nginx-style `location`
directives. It deliberately does not remove or translate them because the
complete block and surrounding Passenger rules must be reviewed together. Ask
the host to remove/replace the invalid Nginx configuration while preserving
the cPanel-generated Passenger/Apache rules if you cannot identify the
intended Apache equivalent.

After cPanel validates the corrected `.htaccess`, an operator may explicitly
ask the script to append `Options -Indexes`:

```bash
bash cpanel_recovery_check.sh \
  --domain webjin.ir \
  --docroot /home/dirwebir/public_html \
  --offline \
  --add-no-index \
  --confirm-htaccess-valid
```

This action backs up the current `.htaccess` to
`$HOME/backups/webjin-htaccess/` with restrictive permissions before writing.
It refuses to proceed if an obvious `location` directive remains. It does not
validate every possible Apache directive; only use it after cPanel or the host
has confirmed the file's syntax is valid. Then verify that cPanel's Indexes
control succeeds.

## 3. Confirm cPanel's app and domain mapping

These settings are managed by cPanel/Passenger and cannot be reliably checked
or changed by a shell script:

1. In **Domains**, confirm `webjin.ir` maps to the intended document root.
2. In **Setup Python App**, confirm the existing WebJin application is mapped
   to `/` for `webjin.ir`; do not remove/recreate apps as a diagnostic step.
3. Confirm its application root, Python runtime, virtual environment, and
   startup file. The repository entry point is `passenger_wsgi.py`.
4. Confirm the application root contains `manage.py`, `requirements.txt`,
   `passenger_wsgi.py`, and `config/settings.py`.
5. Confirm the environment values in the existing app are production values.
   Never paste secrets into the script, terminal output, support requests, or
   this guide.

If the domain-to-app mapping is absent or points to a removed application,
ask the hosting provider to restore the existing Passenger mapping for
`webjin.ir` to the verified WebJin app root and WSGI entry point. Do not change
the database or private media path to address a routing problem.

## 4. Restart and verify

After valid Apache rules and the correct mapping are confirmed, use cPanel's
restart action for that same Python app. Check cPanel **Metrics → Errors** and
the Passenger/application log for startup failures. The script prints likely
log file paths only; it does not expose their contents.

Then verify:

- The homepage and a website detail page load over HTTPS.
- `www.webjin.ir` redirects or serves as intended.
- Static assets load, and the public document root no longer shows a file
  listing.
- Forms, account pages, and the staff dashboard work.
- Public and private uploaded media are still available.

Do not run application migrations or restore a database unless evidence points
to a database/schema problem. A directory listing or domain 404 alone does not
indicate database corruption.
