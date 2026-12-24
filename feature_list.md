# Feature list & bug tracker — WebJin (وب‌جین)

**Updated:** 2026-12-22
**Phase 0:** complete
**Phase 1:** complete as of 2026-12-02
**Current focus:** Phase 2

Full phased detail: `.ai_files/roadmap.md` (restored open items from pre–Phase-0 roadmap).

---

## Phase 0 — closed

- [x] Env secrets / forms Meta / farsi_tags on card
- [x] Management commands + tag delete + error URL names
- [x] Index select_related / soft filters / rating+cache
- [x] Directory tests green

---

## Phase 1 — open (from roadmap + legacy feature list)

### Submit
- [x] Unify submit templates + AJAX progressive enhancement (`submit.html`)
- [x] Tag chips + suggestions on live submit form (endpoint `/tags/suggestions/`)
- [x] Categories always load on active submit form
- [ ] Optional staff email on pending

### Dashboard
- [x] Modal/ID mismatches (edit/delete/status)
- [x] Resolve-report AJAX in UI
- [x] Correct pending/report/category/tag counts
- [x] CSRF on all staff AJAX
- [x] Soft-delete trash, optional reason, deleting actor, and role-based restore
- [x] Useful rating/report columns in moderation tables
- [x] Optional rejection reason for staff status changes

### Permissions / lifecycle
- [x] Document page redirects (302) and forbidden staff AJAX (403 JSON)
- [x] Owner/staff edits of approved websites return them to pending with a clear message
- [x] Show the detail-page edit action to owners and staff when permitted

### Discovery / UX
- [x] Navbar solid after scroll
- [x] Featured only when no filters (confirm)
- [x] Related sites by **tags**
- [x] Pagination UX on large sets
- [x] Suggest policy beyond random
- [x] Missing owner name/email safe on detail
- [x] Rate/review/report UX polish; comments accordion if needed
- [x] Owner/staff edit control on detail

### Hygiene
- [x] Remove broken `farsi/templatetags/farsi.py` if present (file absent)
- [x] Junk files + `custome.css` typo (no matching files remain)
- [x] WhiteNoise single registration
- [x] Only `custom.css` remains; stale `custome.css` absent
- [x] No stale `urls.py` copy outside `config/` or an app
- [ ] Branch tip alignment / optional rename Developement
- [x] CI smoke on PR: migrations, directory tests, and Django check
- [x] Production MySQL and development SQLite setup documented

---

## Phase 2+ (summary — see roadmap)
- [x] SEO: per-page meta, Open Graph, sitemap, structured data
- [x] Fix staff access and keyword editing in django-check-seo
- [x] Add owner-scoped read-only SEO checks on approved detail pages and the submitter dashboard
- [x] Persian Jalali dates and Hindi digits across public and dashboard templates
- [x] Responsive discovery layout, compressed/lazy-loaded approved media, country display, and website statistics
- [x] Let users change their existing website rating from the detail page
- [x] Compact RTL redesign across public, detail, account, staff, static, contact, success, and error templates while retaining existing workflows
- [x] User dashboard icon actions with accessible names and icon-led website statistics
- [x] Confirm user-dashboard website deletion in a dialog with an optional reason
- [x] Admin dashboard icons for actions, metrics, section headings, and table information
- [x] Compact homepage with horizontal category/tag filters, featured recommendations, and responsive website cards
- [x] Compact responsive website detail layout with merged statistics and preserved actions
- [x] Monthly private screenshot candidates with SSRF protection and staff approval (host scheduler required)
- [x] Contact inbox in staff dashboard and authenticated username prefill in contact form
- [x] Staff review management in dashboard with search, status filters, detail, approval, hiding, and deletion
- [ ] Staff user management with account search, role/status filters, paginated details, and protected reversible activation (implementation complete; full-suite release gate pending)
- [ ] System theme, practical color-blindness-friendly accessibility improvements
- [x] Share buttons (copy link + social)
- [ ] Phase 3: cached or scheduled SEO quality overview for approved website pages, with actionable guidance
- Favicon proxy/cache; dark mode
- Product rate limits; approval emails
- [x] Bulk admin tools
- [x] Yektanet display ads in reserved card/footer space
- [x] Phase 2 advertising-management MVP: switch homepage suggestions between automatic selection and a timed, staff-curated list; independently enable the four existing Yektanet placements (default enabled)
- [x] Curated homepage suggestions: retain per-inclusion history and daily aggregate card renders/clicks plus un-attributed website views, approved-review deltas, rating changes, and favorites; do not treat as paid-ad analytics
- [x] Phase 2B: distinct CSP-nonced JavaScript snippets per Yektanet slot with independent enable switches
- [ ] Phase 2B: disclosed media creative uploads
- [ ] Phase 2B first-party aggregate ad impressions/clicks, time-window deltas, and advertiser analytics, separate from organic popularity; no user-level click identities
- Website views, reviews, and favorites are not ad-specific and must not be reported as ad metrics
- [x] About/FAQ/Terms/contact feedback/footer completion
- Claim site; link checker; tag merge
- [x] Private saved websites for logged-in users
- [x] Private user-owned collections for saved websites, with multi-collection assignment and All/Unassigned/per-collection filters
- [x] Bookmark websites and manage collection membership from detail pages and public index cards, including filtered/paginated results
- CI, staging, Sentry, backups, Passenger docs
 - TopAI benchmark gaps: Persian assisted discovery, richer listing filters/attributes,
  category/use-case indexes, sorting and curated lists, verified-listing workflow,
  listing-update flow, listing comparisons, saved listings, disclosed paid placement,
  and optional deal/offer alerts

---

## Display limits

Popular tags 10 · search suggestions 5+5 · featured 6 · detail reviews 10.
No app-level max tags per website.

---

## Agent skills (profitability)

**Now:** business-model, growth, analytics-metrics, conversion-monetization, seo
**Phase 2:** ad-ops-publisher, competitive-intel
**Phase 3:** partnerships-bd, lifecycle-crm

See `.ai_files/roadmap.md` § Agent skills — profitability track.
## TopAI.tools benchmark gap phase mapping

### Phase 1
- [ ] Dedicated public category index and use-case landing pages
- [ ] Public listing-update path for owners or submitters
- [ ] Public update-listing notice and staff-confirmed owner claim workflow
- [ ] Persian FAQ, terms, privacy, and submission-policy pages
- [ ] Core listing-detail attributes and contact links

### Phase 2
- [ ] Persian-first assisted discovery search
- [ ] Extended directory filters and sorting presets
- [ ] Editorial and verified-listing badges
- [ ] Verified-listing review workflow
- [ ] Listing comparison view
- [x] Saved/favorite listings
- [x] Private collections for saved listings, including multi-collection assignment and collection filters
- [ ] Listing screenshots and SSRF-safe optional media
- [ ] Verification, deal, and advertising disclosure pages
- [ ] Paid submission tracks
- [ ] Visibly labeled featured placement
- [ ] WebJin-owned ad-slot inventory with auditable rental campaigns (dates, capacity, pricing, disclosure); eligible subscribers can submit self-serve promotion and campaign-order requests for staff review/setup before activation, without bypassing moderation or organic ranking
- [ ] Deal/offer module
- [ ] Separation of paid-placement and organic analytics

### Phase 3
- [ ] Consent-based personalized recommendations
- [ ] Browser-bookmark import review
- [ ] Persian AI-tools and use-case guides
- [ ] Safe periodic availability and metadata checks
- [ ] Category, listing, deal, and owner-change alerts

### Phase 4
- [ ] Scale assisted discovery after Phase 2–3 evidence
- [ ] Optimize recommendation quality and reporting depth
- [ ] Expand availability-monitoring capacity

