# Spec: Advertising Management MVP

## Problem Statement
Staff need reversible controls over homepage suggestions and existing Yektanet
placements without changing organic discovery or claiming ad-specific reporting.

## User Stories

1. As staff, I want to switch homepage suggestions between automatic selection
   and a curated website list, so that I can manage the homepage without
   changing its default behavior.
   - Acceptance criteria:
     - [x] Automatic selection remains the default and preserves the current
       blend of random, recent, and highly rated approved websites.
     - [x] Curated mode displays at most six currently active entries, newest
       inclusion first, only when no homepage search/category/tag filter is set.
     - [x] Each entry refers only to an approved, non-deleted website and has a
       positive inclusion duration in hours; it stops displaying when that
       duration expires.
     - [x] With no currently eligible curated entries, the suggestions section
       is omitted rather than silently reverting to automatic selection.
     - [x] Staff can add and remove entries and change the mode using
       staff-authorized POST forms protected by Django CSRF middleware.
     - [x] In the approved websites table, staff can add an eligible website
       through a modal opened by its row action; the modal identifies the
       website and requires a positive duration in hours before submission.
       An already listed website offers a remove action instead, and the
       existing suggestions-management section remains available.
     - [x] Anonymous and non-staff users cannot change mode or entries.
2. As staff, I want to enable or disable each existing Yektanet placement
   independently, so that I can control reserved ad surfaces while retaining
   the global script switch.
   - Acceptance criteria:
     - [x] The four existing placement settings (`index-inline`,
       `detail-inline`, `detail-sidebar`, and `footer-inline`) are independent
       and enabled by default.
     - [x] Disabled mounted placements are absent from rendered public HTML;
       enabled mounted placements retain their reserved container and
       disclosure. The `index-inline` setting remains, but its homepage slot
       is not currently mounted.
     - [x] The homepage does not render `index-inline`; the footer slot remains
       on the homepage and detail pages, and both detail-page slots remain.
     - [x] The global script switch and current CSP origins remain unchanged.

## In Scope / Out of Scope

### In scope
- Staff-managed automatic/curated homepage suggestion mode and timed entries.
- Per-row add/remove shortcuts in the approved websites table.
- Independent enable/disable controls for the four existing Yektanet slots.
- Responsive, Persian-first staff controls, migrations, and focused tests.

### Out of scope
- WebJin-owned ad inventory, pricing, creative uploads, campaign scheduling,
  advertiser ordering, or subscriber promotion requests.
- Per-slot custom scripts/media, ad impressions/click events, time-window
  deltas, advertiser analytics, or user-level click attribution.
- Any use of website views, ratings, reviews, or favorites as ad reporting.

Future analytics, if approved, must be first-party aggregate counts separated
from organic popularity; no per-user click identity may be collected.

## Assumptions / Open Questions
- Automatic suggestions remain the default for existing and new installations.
- An empty curated mode intentionally shows no suggestions; it does not fall
  back to automatic selection.
- Inclusion begins when staff adds or re-adds a website. Duration must be at
  least one hour. Re-adding an existing entry restarts its duration.
- Curated entries are ordered newest first; the existing six-item public limit
  remains unchanged.
- No open questions block implementation.

## Names introduced

| Kind | Name | Naming-law rule |
|---|---|---|
| Model | `HomepageSuggestionSettings` | English `PascalCase` model |
| Model | `HomepageSuggestion` | English `PascalCase` model |
| Model fields | `use_curated_suggestions`, `duration_hours`, `included_at`, `expires_at` | English `snake_case`; boolean uses `use_` |
| Form | `HomepageSuggestionForm` | `<Thing>Form`, English `PascalCase` |
| View and URL names | `manage_homepage_suggestions`, `add_homepage_suggestion`, `remove_homepage_suggestion` | English `snake_case` actions; each URL name matches its view |
| URL paths | `admin-dashboard/homepage-suggestions/`, `admin-dashboard/homepage-suggestions/add/`, `admin-dashboard/homepage-suggestions/<int:pk>/remove/` | English kebab-case paths |
| Template tag | `advertising_slot_enabled` | English `snake_case` |
| Model fields | `is_index_inline_enabled`, `is_detail_inline_enabled`, `is_detail_sidebar_enabled`, `is_footer_inline_enabled` | English `snake_case`; booleans use `is_` |
| DOM IDs | `addHomepageSuggestionModal`, `addHomepageSuggestionModalTitle`, `addHomepageSuggestionWebsiteName`, `addHomepageSuggestionDurationHours` | English `camelCase`; modal uses `<action><Entity>Modal` |
| Data attributes | `data-website-id`, `data-website-title` | English kebab-case |
| JavaScript variables | `addHomepageSuggestionModal`, `triggerButton`, `websiteInput`, `websiteName`, `durationInput` | English `camelCase` |

## Revision Notes
- 2026-12-22: Initial Phase 2 advertising-management MVP scope.
- 2026-12-22: Removed the middle homepage `index-inline` slot at the owner's
  direction; retained the footer and detail-page slots and all four settings.
- 2026-12-23: Added and verified a duration modal with per-row add/remove
  shortcuts for approved, non-deleted websites in the staff dashboard.
