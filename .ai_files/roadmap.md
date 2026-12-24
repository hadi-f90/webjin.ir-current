# WebJin (dirweb.ir / webjin.ir) Development Roadmap

Persian web directory for discovering and submitting Iranian/Farsi websites.
Stack: Django 6, Bootstrap 5 RTL, taggit, django-simple-captcha, django-csp,
Vazirmatn, Jalali via `farsi` app only (FarsiSaz removed).

See `.ai_files/technical-conventions.md` for locked decisions.
See `feature_list.md` for the day-to-day checklist.
See `AGENTS.md` for agent onboarding.

**Phase 0 closed:** 2026-08-03 (forms, settings, tags, commands, error URL names, tests green).
**Phase 1 closed:** 2026-12-02 (submission/moderation loop, dashboard, discovery UX, CI smoke, deployment docs).
**Current focus:** Phase 2 — gated behind Phase 1 verification.

---

## Phase 0 — Foundation (DONE)

| Item | Result |
|------|--------|
| Env-driven settings (`SECRET_KEY`, `DEBUG`, `MYSQL_*`); no plaintext password on tip | Done |
| `WebsiteSubmitForm` full Meta + `QuickSubmitForm` `fields=['title','url']` + captcha | Done |
| `website_card.html` `{% load farsi_tags %}` | Done |
| Management commands: empty `__init__`, `directory.models` (not `websites` / `your_app`) | Done |
| Tag delete: `Website.objects.filter(tags=tag)` (taggit has no `tag.websites` manager) | Done |
| Error templates (401/403/404/500): real URL names (`index`, `contact_page`, …) | Done |
| Index: `select_related('category')`, limited featured, soft invalid category/tag filter | Done |
| Rating path + LocMem `CACHES` for django-ratelimit (`block=False` on rate) | Done |
| Directory test suite green | Done |
| `.env.example` / README env table | Done |

**Ops (not blocked on code):** rotate any MySQL password that appeared in old git history; secrets only in host env.

---

## Decision matrix — residual items (from 2026-08-02 audit)

| Priority | Item | Phase | Status |
|----------|------|-------|--------|
| P0 | Secrets / forms / card load / commands / tag delete / error URLs | 0 | **Done** |
| P1 | Broken legacy `farsi/templatetags/farsi.py` (`core.utils` import) | 1 hygiene | Open if file still present |
| P1 | Junk files (`concatenated_output.txt`, `.hermes-tmp.*`, `custome.css`) | 1 hygiene | Open — use `scripts/clean_junk.sh` |
| P1 | Duplicate WhiteNoise registration when `DEBUG=False` | 1 hygiene | Verify / dedupe |
| P1 | Admin modal ID mismatches | 1 dashboard | Open |
| P1 | CSRF consistency on staff AJAX | 1 dashboard | Open |
| P2 | Multiple submit templates → one public path | 1 submit | **Done** |
| P2 | `custom.css` vs `custome.css` | 1 hygiene | Open |
| P2 | `to_jalali` optional `fmt` argument | 2 / farsi polish | **Done** |
| P3 | Rename branch `Developement` → `development` | 1 hygiene | Optional |
| Keep | `main` ≡ development tip after merges | continuous | Ongoing |

---

## Phase 1 — MWS completion (current)
**Goal:** Moderated submission → public discovery loop is polished and safe for daily use.

### 1.1 Submission UX

- [x] Single public submit path (`submit.html` + `PublicWebsiteSubmitForm`, AJAX + POST fallback)
- [x] Consistent URL name + success redirect + messaging
- [x] Tag chips + suggestions on live submit (`/tags/suggestions/`)
- [x] Categories reliably available on the active submit form
- [ ] Optional: email staff on new pending submission

### 1.2 Staff / admin dashboard

- [x] Fix modal / ID mismatches (`editWebsiteModal` vs `editModal`, missing hidden fields for status/delete URLs)
- [x] Resolve-report AJAX wired via confirmStatusModal + hidden action fields
- [x] Counts in context: `pending_count`, report count, category/tag website counts (lists stay correct)
- [x] CSRF on all staff AJAX endpoints verified
- [x] More useful columns on site/category/tag tables (optional within Phase 1)
- [x] Soft-delete trash, optional reason, deleting actor, and role-based restore (keep moderation statuses unchanged)

### 1.3 Permissions & lifecycle messaging

- [x] Document and align **302 vs 403** for non-owner edit and non-staff AJAX
- [x] Owner edit of approved site resets to `pending` with clear user-facing message
- [x] Edit button visible for owner + staff on detail when allowed

### 1.4 Public discovery & UX

- [x] Navbar stays **solid** after scroll (no unwanted transparency)
- [x] Empty states aligned with directory chrome
- [x] Featured/random block only when no category/tag/search filters (confirm behavior)
- [x] Related sites prefer **shared tags** (not only same category / random)
- [x] Pagination UX: more page numbers / clearer nav on large result sets
- [x] Suggest policy beyond pure random (recent, higher rated — product pick)
- [x] Handle missing owner name/email on detail without broken layout
- [x] Report / rate / review UX polish (placement, accordion for comments if needed)

### 1.5 Hygiene & repo

- [x] Remove or quarantine broken `farsi/templatetags/farsi.py` if still present (file absent)
- [x] Run junk cleanup (`concatenated_output.txt`, hermes temps, `custome.css` typo); no matching junk files remain
- [x] Dedupe WhiteNoise middleware registration
- [x] Resolve `custom.css` vs `custome.css` (keep one); `custome.css` absent
- [x] Audit duplicate / stale `urls.py` copies if any remain outside `config` + apps
- [ ] Align `main` ↔ development tips after each merge
- [ ] Optional: rename `Developement` → `development`
- [x] CI smoke on PR: `migrate` + `test directory` + `check`
- [x] Production MySQL + dev SQLite documented in README (keep current)

**Instrumentation (optional in Phase 1):** baseline metrics with `analytics-metrics-agent` so Phase 2 growth is not blind.

**Phase 1 success criteria:**
Anonymous submit → pending → staff approve from dashboard (modals work) → site on index with category/tags → user rates/reviews/reports → staff sees report. Navbar and submit path feel finished; no known P0 crashers.

### Recommended Phase 1 execution order

1. Verify CSRF enforcement and token delivery on every staff AJAX endpoint.
2. Resolve broken legacy modules, WhiteNoise/CSS duplication, stale URL copies, and confirmed junk.
3. Align owner-edit lifecycle and permission responses (`pending` reset, 302 vs 403, and edit visibility).
4. Finish essential dashboard and discovery UX (empty states, filter behavior, pagination, owner details, and rate/review/report flow).
5. [x] Decide optional dashboard scope: staff notification email remains optional and not enabled; extra table columns and a rejected reason are included.
6. Run CI smoke checks and verify production-MySQL/dev-SQLite documentation; close Phase 1 only when the success criteria above pass.

## TopAI.tools benchmark gap — 2026-11-21

Benchmark basis: public browsing, search, submit, update, category, and deals experiences on
TopAI.tools / TopAI.deals. This is a feature-gap roadmap, not a request to copy its visual design,
content, branding, or external ranking model. Relevance for WebJin must be decided by the
product, security, and Persian-RTL requirements before implementation.

### 1A — Core directory and trust foundation (Phase 1)
- [ ] Add a dedicated public category index and use-case landing pages with stable Persian and
  ASCII URL names, including search, sorting, pagination, and empty states.
- [ ] Add a public listing-update path for owners or submitters, with change review and
  pending-status behavior consistent with the locked website lifecycle.
- [ ] Add a public “update listing” notice/status and staff-confirmed owner claim workflow.
- [ ] Publish FAQ, terms, privacy, and submission-policy pages in Persian, without broken or
  fabricated contact claims.
- [ ] Add listing detail attributes for core data and contact links, with broken-media fallbacks.

### 2A — Discovery and trust expansion (Phase 2)
- [ ] Add a Persian-first assisted discovery search that translates a visitor's task into category,
  tag, and attribute filters; keep ordinary keyword search available and return an explainable
  result set rather than relying on an unaudited model-only answer.
- [ ] Expand directory filters from category/tag to purpose, input, output, audience, platform,
  pricing, verification, API, open-source status, mobile app, and browser extension where
  meaningful for a website/listing.
- [ ] Add sorting and discovery presets for recent, popular, highest rated, free, open source,
  verified, and top 100-style curated lists.
- [ ] Add editorial/listing badges with explicit, staff-visible rules: free, open source,
  mobile app, API, browser extension, and verified.
- [ ] Add a verified-listing review workflow: staff criteria, evidence, verification state,
  expiry/re-review, and clear public disclosure of what “verified” means.
- [ ] Add factual comparison views for 2–N listings when sufficient, normalized attributes exist;
  do not present unverified claims or scraped rankings as editorial fact.
- [x] Add saved/favorite listings for logged-in users, with private default visibility and easy
  removal.
- [x] Organize saved listings into private, user-owned collections with multi-collection
  assignment and All/Unassigned/per-collection filters.
- [x] Add bookmark and collection controls to approved listing detail pages and public index cards,
  including filtered and paginated results, with same-page return navigation.
- [ ] Add listing-detail platforms, pricing-model, API, data/contact links, screenshots, and
  optional-media fields with SSRF-safe ingestion and broken-media fallbacks.
- [ ] Publish verification, deal, and advertising disclosure pages in Persian.

### 2B — Monetization and offers (Phase 2, gated by business/analytics specs)
- [ ] Add clearly disclosed paid submission tracks such as priority review or featured listing,
  after capacity, pricing, refund, and editorial-review policy are defined.
- [ ] Keep featured placement visibly labeled and enforce one or more standard slots by policy,
  avoiding ad-like rankings in ordinary relevance/order.

#### Advertising inventory and promotion

- [ ] Create an advertising inventory for WebJin-owned placements (for example, suggested websites,
  the left sidebar, cards, and footer). Let staff manage which slots are available to rent, campaign
  dates, capacity, pricing/fee state, disclosure, and campaign controls; keep these placements
  distinct from Yektanet network ads.
- [ ] Let eligible subscribers submit self-serve promotion and campaign-order requests for their
  own websites after commercial terms are defined; require staff review and campaign setup before
  activation. Requests or payment must not bypass website moderation, guarantee placement, or
  change organic ranking.
- [ ] Separate paid placement analytics from organic popularity metrics; never alter a site's
  rating, reviews, or organic relevance solely because it is paid.

- [ ] Add a deal/offer module: official offer, expiration, discount code, disclosure, staff approval, alert subscription, and a user-requested-deal queue.

### 3A — Personalization and content (Phase 3)
- [ ] Add “for you” recommendations only after consent/privacy and recommendation quality rules;
  first implement anonymous, explainable recommendations based on category/tag/attributes.
- [ ] Add importable browser bookmarks and confirm matching/new submission records in a review
  step, preserving the existing pending lifecycle.
- [ ] Add Persian AI-tools/user guides and use-case hubs with sitemap and structured navigation.
- [ ] Add periodic availability and metadata checks with privacy, SSRF, timeout, and Iran
  reachability safeguards; expose only an accurate “last checked” status.
- [ ] Add alert preferences for new listings, category updates, deal updates, and claimed-owner
  changes, with unsubscribe and rate limiting.

### 4A — Advanced scale and optimization (Phase 4)
- [ ] Promote the benchmark features to Phase 4 only after measurable Phase 2–3 adoption:
  scale assisted discovery, optimize recommendation quality, add campaign reporting depth,
  and expand availability-monitoring capacity.
- [ ] Keep all advanced additions opt-in and reversible; do not change organic ranking,
  ratings, reviews, the moderation lifecycle, or public disclosure requirements.

### Benchmark acceptance gates
1. No TopAI.tools or TopAI.deals clone: names, URLs, copy, layout, ranking, badge claims, and
   monetization disclosures must be original and suitable for WebJin.
2. No feature may silently change the locked `pending → approved | rejected` lifecycle.
3. Assisted search may use model-assisted query expansion only as a retrieval aid; it must not
   invent listings, attributes, verification, ratings, or availability.
4. Verified, open source, free, API, mobile, and browser-extension labels require a source/evidence
   field or explicit staff-confirmed editorial status.
5. Any deal or paid submission remains optional, disclosed, reversible, and separated from organic
   ranking/relevance.
6. Before implementation, run product requirements, naming-law, security, testing, Persian QA,
   watchdog, final gate, and documentation in that feature's agreed chain.

---

## Phase 2 — Polish & trust

- [x] SEO: per-page meta, Open Graph, sitemap (`django-sitemaps` in deps), structured data for listings
- [x] Repair staff access and verify django-check-seo checker and keyword editing
- [x] Add owner-scoped, read-only SEO checks to approved website details and the submitter dashboard; retain staff-only keyword editing
- [ ] Cache favicon and staff-approve it before public display
- [x] Owner/staff thumbnail and screenshot media on cards and detail pages; compress derivatives, cap detail image size, and lazy-load below-fold media
- [x] Monthly self-hosted screenshot candidate command with SSRF safeguards and staff approval before replacement (host scheduler required)
- [x] Mobile discovery: show suggestions and websites before filters; the homepage now uses horizontal category/tag chips instead of a collapsed filter panel
- [x] Compact, RTL-first website detail layout with merged public statistics, media, actions, reviews, reporting, related websites, and responsive sidebar
- [x] Share buttons (copy link + social)
- [ ] Rate limiting restored product-wide on submit, rate, review, report
- [ ] Email: approval/rejection to `owner_email`; contact form → admin inbox
- [x] Admin dashboard: filters, search, bulk approve/reject
- [x] Admin dashboard: contact inbox with search/filter, message detail, spam triage, and delete
- [ ] Admin dashboard: searchable user management with role/status filters, account details, pagination, and protected reversible activation (implementation complete; full-suite release gate pending)
- [x] Review moderation queue (`is_approved` used consistently; new reviews await staff approval)
- [ ] Accessibility pass (RTL forms, focus, contrast)
- [ ] Staff dashboard: bulk tag/category merge and synonym management
- [x] Advertising management MVP: staff can switch homepage suggestions between the existing automatic selection and an approved, non-deleted curated list with per-site expiry; automatic mode remains the default and the six-item display limit remains in force.
- [x] Advertising management MVP: staff can independently enable or disable the four existing Yektanet placements while retaining the global script switch.
- [x] Advertising management: configure a distinct optional, CSP-nonced JavaScript snippet per placement; snippets render only in their enabled slot. The retained `index-inline` setting/snippet is not mounted on the current homepage.
- [x] Curated homepage suggestions: retain per-inclusion history and daily aggregate counts for card renders/clicks plus un-attributed website views, approved-review deltas, rating changes, and favorites; keep distinct from paid-ad metrics.
- [x] Staff dashboard: single and bulk website status changes (approve/reject) with optional reason
- [x] Compact detail page with tighter spacing, statistics icons, and action layout based on the supplied wireframe
- [x] Compact RTL redesign of shared chrome and public, account, staff, static, contact, and error pages with existing workflows preserved
- [x] User dashboard: icon-led statistics and icon-only actions with accessible names
- [x] User dashboard website deletion: confirmation dialog with an optional reason
- [x] Adapt the supplied compact homepage design into the live index while preserving search suggestions, combined filters, recommendations, approved media, ads, empty states, and pagination
- [x] Staff dashboard: icon-led actions and information across overview, tables, moderation, and content tools
- [x] Dark mode toggle
- [x] Error pages fully extend shared directory/base chrome (beyond URL-name fix)
- [ ] Caching for index category counts / popular tags (LocMem done; Redis optional)
- [x] `to_jalali` optional format argument (farsi API polish)
- [x] Prefill the contact form's name with the logged-in username and prevent editing
- [x] Store and display a website's country with an accessible flag and country name; omit it when unknown
- [x] Save and list favorite websites for logged-in users
- [x] Add bookmark and collection controls to website detail pages and public index cards
- [x] Allow logged-in users to update their website rating from the detail page while preserving one rating per user/site
- [ ] Add language-model-assisted tag/category suggestions on submission and staff tools for adding/editing tags and categories; staff must review and confirm changes
- [x] Integrate Yektanet display ads using the existing approved CSP origins and reserved card/footer space that avoids layout shift (CLS).
- [x] About / FAQ / Terms / contact response handling / footer completion (form feedback retained; staff email replies deferred to Phase 3)
- [x] Website statistics for staff/owners/public detail: ratings, approved reviews, views, creation date; reports staff-only

### Advertising scope and deferred work

- The advertising-management MVP controls homepage suggestions and the four
  existing Yektanet placements only. It does not create WebJin-owned rental
  inventory or advertiser reporting.
- WebJin-owned inventory and the subscriber promotion/order flow remain tracked
  in the Phase 2B inventory and promotion items above.
- [x] Phase 2B: add per-slot custom scripts, separate from the shared Yektanet
  loader, with per-slot controls and the existing CSP policy.
- [ ] Phase 2B: define and upload disclosed media creatives separately from
  the Yektanet network integration.
- [ ] Phase 2B: if approved, add first-party aggregate ad impressions/clicks
  and time-window deltas, with advertiser analytics separated from organic
  popularity metrics.
- [ ] User-level click attribution is out of scope; do not collect or retain
  per-user click identities.
- Website view counts, reviews, and favorites are directory activity, not
  ad-specific metrics, and must not be presented as ad reporting.

Use **seo-agent**, **business-model-agent**, **growth-agent**, **analytics-metrics-agent**, and **conversion-monetization-agent** as listed in *Agent skills — profitability track*. Add **ad-ops** and **competitive-intel** skills when ads/competitors become active work.

---

## Phase 3 — Engagement & quality

- [ ] Cached or scheduled SEO checks for approved website detail pages, with a staff dashboard list of pages with poor results and actionable guidance; do not crawl all listings synchronously on dashboard requests.
- [ ] “Claim this website” ownership verification (DNS or email domain)
- [ ] View counts per site (privacy-respecting, no required third-party analytics)
- [ ] Periodic website availability checker and last-checked status on detail pages; keep checks server-side, SSRF-safe, and account for reachability from Iran
- [ ] Tag synonyms / merge UI for staff
- [ ] Public user profiles (optional, privacy-first)
- [ ] Import user-exported browser bookmarks (Firefox/Chromium); confirm entries before submitting them
- [ ] Add staff email replies to contact messages after defining sender configuration, reply policy, delivery/error handling, and privacy requirements

---

## Phase 4 — Ops & hardening

### Release1.2 cPanel cutover — 2026-11-20 (deployed; post-deploy verification)

**Status:** The owner reports that Release1.2 is now running at `webjin.ir`. The initial root-domain under-construction page and cPanel “no app” message cleared after waiting for the slow host to complete the cutover. Keep the Phase 4 deployment items open until post-deploy checks and rollback readiness are confirmed.

**Actions completed / observed**

- Confirmed the host offers Python 3.13.5, meeting the project's Python >=3.12 requirement.
- Transferred Release1.2 manually through cPanel because Git commands were unavailable on the host.
- Verified the new app under `/beta`, then completed the production update at `webjin.ir`.
- Observed `migrate --plan` warning `django_check_seo.Page (models.W036)`: MariaDB will not create that package model's conditional unique constraint. This is a warning, not proof that the WebJin migrations failed.
- During troubleshooting, the app-root `.env` shown had `DEBUG=True` and loopback-only `DJANGO_ALLOWED_HOSTS`. `passenger_wsgi.py` loads `.env` with `override=True`; confirm production values were corrected. A Django secret was exposed during troubleshooting and must be rotated if that has not already been done. Do not record its value here.

**Remaining actions**

1. Verify the live app reports `DEBUG=False`, the correct production `ALLOWED_HOSTS`, and the intended MySQL backend/database; confirm `.env` and cPanel variables do not conflict.
2. Rotate the exposed Django secret if not already rotated, and keep it outside the upload archive and repository.
3. Confirm a fresh production MySQL backup exists and review the applied migration state. Decide whether the SEO package's unsupported conditional constraint is acceptable or needs follow-up.
4. Smoke-test the live root domain and any aliases, static assets, captcha submission, login/registration, contact form, and staff dashboard. Check Passenger logs after the host has had time to settle.
5. Preserve the Release1.1 files and rollback instructions until Release1.2 is stable. Record the final cPanel app/domain mapping and manual upload procedure; close Phase 4 deployment items only after the checks pass.

- [ ] CI: migrate + test + `check --deploy` on every PR
- [ ] Staging environment with production-like env vars
- [ ] Log aggregation / error reporting (Sentry or equivalent)
- [ ] Backup + restore drill for MySQL
- [x] Document local release packaging and a guarded, existing-app cPanel/Passenger
  update procedure in `installation_guide.md`
- [ ] Verify and record the exact live app root, domain mapping, environment source,
  and restart procedure after checking the current host configuration
- [ ] History hygiene: old secret-tipped branches deleted or rewritten after password rotation

---

## Website lifecycle (locked)

```
submit → pending → approved | rejected
```

- Public index/detail: `status='approved'` only
- Tags via taggit; categories are flat (no nested trees)
- Dates: Gregorian in DB; Jalali only in templates

## AJAX contract (locked)

- Staff: `require_POST` + `staff_member_required`
- JSON: `{"status": "success"|"error", "message": "...", ...}`
- CSRF: cookie / meta + `X-CSRFToken`
- Progressive enhancement preferred

## Display limits (by design)

| Surface | Limit |
|---------|-------|
| Popular tags sidebar | 10 |
| Search suggestion sites / tags | 5 each |
| Combined suggestions | 10 |
| Featured block | 6 |
| Reviews on detail | 10 |

Tag count per website is unlimited.


## Agent skills — profitability track

### Available now (essential)

| Skill | Use for |
|-------|---------|
| `business-model-agent` | Revenue model choice and sequencing |
| `growth-agent` | Visitor + listing acquisition plans |
| `analytics-metrics-agent` | KPIs, funnels, event dictionary |
| `conversion-monetization-agent` | Featured/priority/claim UX + disclosure |
| `seo-agent` | Organic traffic research and specs |

Typical order when money is in scope:

```
business-model → analytics-metrics + growth
        → conversion-monetization → product-requirements
        → ui-ux + django-backend → security + testing-qa
        → seo (ongoing) → documentation
```

### Scheduled for later phases (do not create until needed)

| Phase | Planned skill | Purpose |
|-------|---------------|---------|
| **Phase 2** | `ad-ops-publisher-agent` | Ad slot map, density, CLS, network policy (e.g. Yektanet) |
| **Phase 2** | `competitive-intel-agent` | Periodic landscape of other directories / pricing |
| **Phase 3** | `partnerships-bd-agent` | Co-branded niches, hoster/agency packages, outreach kits |
| **Phase 3** | `lifecycle-crm-agent` | Owner emails: approved, featured offer, claim reminders |

Phase 4 remains ops (CI, staging, Sentry, backups) — no new revenue agent required by default.


## Branch policy

- Keep `main` and development branch tips aligned after merges
- Feature work: short-lived branches → PR into `main`
- Do not commit secrets, concatenated dumps, or editor temp files
