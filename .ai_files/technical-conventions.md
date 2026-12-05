# Technical Conventions — WebJin (dirweb.ir)

Single source of truth for cross-cutting technical decisions.

For day-to-day coding style, see `.ai_files/coding-conventions.md` when it exists.

## Stack

- **Python >=3.12**; **Django 6.0.3 is pinned** in `requirements.txt`
- Official Django 6.1 documentation is the stable 6.1 reference for
  2026-11-18, but this status does not authorize a dependency upgrade:
  [Python version support](https://docs.djangoproject.com/en/6.1/faq/install/#what-python-version-can-i-use-with-django)
  and [database support](https://docs.djangoproject.com/en/6.1/ref/databases/).
- Official 6.1 database guidance specifies MySQL >=8.4 and SQLite >=3.37,
  recommends MySQL utf8mb4 and InnoDB. Framework guidance is compatibility
  information, not proof of the configured server version.
- MySQL utf8mb4 is the production target and SQLite is the development
  target. Backend-sensitive behavior must be tested on both SQLite and MySQL.
- Apps: `directory` (core), `contact`, `farsi` (Persian template tags), `config`
- Frontend: Bootstrap 5 **RTL**, Bootstrap Icons, Vazirmatn (bundled static)
- Tags: **django-taggit** (+ optional autosuggest)
- Captcha: django-simple-captcha
- Forms: django-crispy-forms + crispy-bootstrap5 where used
- Security: django-csp, Django security middleware, WhiteNoise for static
- DB: SQLite in DEBUG; MySQL (utf8mb4) in production
- Optional: Redis cache, django-ratelimit, django-jalali / jdatetime for display

## Dependencies and ecosystem tools

- Before implementing functionality that may already exist, search the installed
  stack and maintained Django/Python packages for a suitable solution.
- Evaluate Django/Python compatibility, maintenance activity, security posture,
  licensing, privacy/data handling, and operational cost before adding a package.
- Prefer existing framework or project dependencies when they meet the
  requirement; do not add a package solely to avoid a small, well-scoped helper.
- If no suitable package exists, implement the smallest maintainable solution
  inside this repository. Do not publish or upload project code to a cloud
  service/package registry without the owner's explicit approval and destination.

## Language & locale

- Default `LANGUAGE_CODE = 'fa-ir'`, `TIME_ZONE = 'Asia/Tehran'`
- UI strings and templates are **Persian-first, RTL**
- Dates stored as timezone-aware Gregorian in DB; **Jalali display only** via
  `farsi` template tags (`to_jalali`, `to_hindi`, `truncate_persian`)
- Never store Jalali strings in the database

## Website lifecycle

- Status values: `pending` → `approved` | `rejected`
- Public index and detail only show `status='approved'`
- New submissions always start as `pending`
- Owner or staff edit of an approved site **should reset to pending** unless
  staff is editing from admin dashboard (document per-view behavior in specs)
- Soft deletion is separate from moderation status: `is_deleted=True` hides a
  website from all public discovery without changing `pending`, `approved`, or
  `rejected`. Staff can restore any deleted website; an owner can restore only
  a website that owner deleted. Keep the latest deleting account, timestamp,
  and optional reason visible only to staff and the owning account.
- Tags via taggit `TaggableManager`; categories are a separate `Category` FK
  (tags replace subcategories — do not add nested Category trees)

## URLs & slugs

- Prefer slug-based public URLs: `/website/<slug>/`
- Auto-slugify from title; optional custom slug; uniqueness enforced in model
  `save()` and form `clean_custom_slug`
- Normalize user URLs: if missing scheme, prepend `https://`

## AJAX conventions

- Staff AJAX endpoints: `require_POST` + `staff_member_required`
- JSON shape: `{"status": "success"|"error", "message": "...", ...}`
- CSRF: cookie or `meta[name=csrf-token]`; send `X-CSRFToken` + form body token
- Prefer progressive enhancement: forms work without JS; AJAX is enhancement
- Staff AJAX requests by anonymous or non-staff users return HTTP 403 JSON with
  the standard `status` / `message` keys. Page requests keep their normal login
  redirects; an authenticated non-owner edit request redirects to the detail
  page with a Persian denial message.

## Security

- Secrets only in environment / `.env` (never commit real keys or DB passwords)
- CSP: allow only needed script origins; the existing Yektanet integration uses
  `cdn.yektanet.com` for scripts/frames and `audience.yektanet.com` plus
  `ua.yektanet.com` for connections. Do not allow local ad-daemon origins.
- Inline scripts must use the per-response `django-csp` nonce; never enable
  `'unsafe-inline'` to make scripts work.
- Captcha on anonymous submit; rate-limit submit/rate/review/report
- Staff dashboard never exposed without `is_staff`
- XSS: escape user content in templates; build DOM from untrusted text with
  `textContent` rather than `innerHTML`; be careful with `|safe` and favicon HTML

## Static & media

- `STATICFILES_DIRS` → project `static/`; collect to `staticfiles/`
- Website image candidates and approved derivatives live under `PRIVATE_MEDIA_ROOT`;
  pending files have no public URL, and approved files are served only through a
  view that checks the website and asset approval state. Keep both media roots
  out of version control; django-cleanup handles orphaned files.
- Monthly screenshot candidates are generated by
  `python manage.py capture_website_screenshots --limit 25`; Chromium is the
  default, or use `--browser firefox` with host-installed Firefox and
  geckodriver. `SCREENSHOT_BROWSER_PATH` and (for Firefox)
  `SCREENSHOT_WEBDRIVER_PATH` may point to their executables. Schedule this
  command with the host's monthly scheduler and run it as the unprivileged
  application user. Both browsers route website traffic through a local proxy
  that resolves and pins public IPs, rejects non-public destinations, and
  rechecks every redirected request. Captures remain private until staff
  approval; failed captures and rejected candidates do not replace the current
  approved image. Do not disable browser sandboxing. JavaScript is disabled
  during capture to prevent page scripts from making network requests outside
  the guarded HTTP proxy; sites that require client-side rendering may need a
  staff-uploaded screenshot instead. For rollback, pause the host scheduler and
  redeploy the previous application/dependency version; no schema migration is
  required, and existing approved media remains unchanged.

## Testing expectations

- Run Python tests and checks with the project's virtual environment, never the
  system interpreter. Reuse an existing project virtual environment; if none
  exists, create `.venv` with the supported Python version and install
  `requirements.txt` there before running tests.
- Model/form unit tests for URL normalize, slug uniqueness, status transitions
- View tests for permission (anonymous vs staff) on AJAX moderation endpoints
- Tests that trashed websites are excluded from public pages and that only
  authorized owners/staff can view and restore them
- Template/integration tests for RTL critical paths when feasible
- Before finalizing a feature task, mark each fully implemented roadmap and feature-list checkbox as done and return a concise PR title/body message for the change

## Naming

- Apps and modules: English identifiers; verbose_name / UI: Persian
- Template package: `directory/templates/directory/`
- URL names: snake_case English (`website_detail`, `admin_dashboard`)
