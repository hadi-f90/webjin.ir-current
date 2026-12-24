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
     - [x] Staff can configure a distinct optional JavaScript snippet for each
       of the four placements; the shared global script remains the Yektanet
       loader.
     - [x] A snippet is emitted only inside its matching rendered placement
       when both global advertising and that placement are enabled. Disabling
       a placement suppresses its markup and snippet without disabling other
       placements.
     - [x] Empty snippets emit no inline script; non-empty snippets use the
       per-response CSP nonce and cannot add new CSP origins.
     - [x] Snippet fields accept JavaScript content only, reject opening or
       closing `<script>` elements, and are editable only by staff through the
       existing CSRF-protected POST endpoint.
3. As staff, I want a daily history of homepage suggestion exposure and website
   activity during each suggestion period, so that I can review how the
   suggestions performed without confusing activity with paid-ad attribution.
   - Acceptance criteria:
     - [x] Each suggestion inclusion or renewal creates a separate period; a
       removal ends that period without deleting its history. Expired and
       removed periods remain visible in staff reporting.
     - [x] Daily aggregate counters track suggestion-card renders and clicks,
       website detail-page views, net changes in approved reviews, rating
       submissions/changes and net star points, and favorite additions/removals.
     - [x] Pending reviews do not count as approved-review activity. Approving,
       unapproving, or deleting an approved review changes the period's
       approved-review delta by +1 or -1, when the period is active.
     - [x] Detail views, reviews, ratings, and favorites are described as
       activity during the suggestion period, not as actions caused by the
       suggestion. Suggestion-card clicks are tracked separately.
     - [x] Metrics contain no user, IP address, user-agent, referrer, or raw
       search-query identifiers; only daily counts are stored.
     - [x] Metrics are visible to staff in the dashboard and are retained after
       a suggestion is removed or expires. Public users cannot view the history
       or access staff controls; eligible public interactions may increment
       aggregate counters without storing user identity.

## In Scope / Out of Scope

### In scope
- Staff-managed automatic/curated homepage suggestion mode and timed entries.
- Per-row add/remove shortcuts in the approved websites table.
- First-party daily aggregate reporting for curated suggestion periods and
  un-attributed website activity during those periods.
- Independent enable/disable controls for the four existing Yektanet slots.
- A distinct optional inline JavaScript snippet per placement, separate from
  the shared Yektanet loader.
- Responsive, Persian-first staff controls, migrations, and focused tests.

### Out of scope
- WebJin-owned ad inventory, pricing, creative uploads, campaign scheduling,
  advertiser ordering, or subscriber promotion requests.
- WebJin-owned ad-slot impression/click events, advertiser analytics, or
  user-level click attribution. Suggestion-card renders/clicks are suggestion
  metrics, not paid-ad events.
- Any use of website views, ratings, reviews, or favorites as ad reporting.

Suggestion-period activity is a time-window aggregate, not proof that the
homepage suggestion caused a website view, rating, review, or favorite. Any
future paid-placement analytics must remain separate from this report and from
organic popularity; no per-user click identity may be collected.

## Assumptions / Open Questions
- Automatic suggestions remain the default for existing and new installations.
- An empty curated mode intentionally shows no suggestions; it does not fall
  back to automatic selection.
- Inclusion begins when staff adds or re-adds a website. Duration must be at
  least one hour. Re-adding an existing entry restarts its duration.
- Curated entries are ordered newest first; the existing six-item public limit
  remains unchanged.
- Each add/renewal starts a distinct suggestion period. Daily counters only
  increment while that period and curated mode are active; pausing curated mode
  does not erase prior history.
- Migration creates one period from each existing suggestion's currently
  stored inclusion and expiry timestamps; older renewals and interactions from
  before this feature cannot be reconstructed.
- Suggestion-card impressions count rendered cards, not unique people or
  viewport-visible cards. Suggestion clicks count clicks on curated cards.
- Website activity metrics aggregate eligible activity during an active period
  without claiming that the homepage suggestion caused it.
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
| Template tag | `advertising_slot_script` | English `snake_case`; returns only the named slot's configured snippet |
| Model fields | `index_inline_script`, `detail_inline_script`, `detail_sidebar_script`, `footer_inline_script` | English `snake_case`; each names one placement |
| Model fields | `is_index_inline_enabled`, `is_detail_inline_enabled`, `is_detail_sidebar_enabled`, `is_footer_inline_enabled` | English `snake_case`; booleans use `is_` |
| DOM IDs | `addHomepageSuggestionModal`, `addHomepageSuggestionModalTitle`, `addHomepageSuggestionWebsiteName`, `addHomepageSuggestionDurationHours` | English `camelCase`; modal uses `<action><Entity>Modal` |
| Data attributes | `data-website-id`, `data-website-title` | English kebab-case |
| JavaScript variables | `addHomepageSuggestionModal`, `triggerButton`, `websiteInput`, `websiteName`, `durationInput` | English `camelCase` |
| Models | `HomepageSuggestionPeriod`, `HomepageSuggestionDailyMetric` | English `PascalCase` model names |
| Metric fields | `suggestion_impressions`, `suggestion_clicks`, `detail_views`, `approved_review_delta`, `rating_submissions`, `rating_changes`, `rating_points_added`, `rating_points_delta`, `favorite_additions`, `favorite_removals` | English `snake_case`; deltas are signed integer measures |
| Metric event names | `homepage_suggestion_impression`, `homepage_suggestion_click`, `website_detail_view`, `approved_review_delta`, `rating_submitted`, `rating_changed`, `favorite_added`, `favorite_removed` | English `snake_case` event names; see `.ai_files/metrics-framework.md` |
| Constant | `HOMEPAGE_SUGGESTION_METRIC_FIELDS` | English `UPPER_SNAKE_CASE` constant |
| View and URL name | `record_homepage_suggestion_click_ajax` | English `snake_case`; AJAX action ends in `_ajax` |
| URL path | `ajax/homepage-suggestions/<int:pk>/click/` | AJAX path is kebab-case under `/ajax/` |

## Revision Notes
- 2026-12-22: Initial Phase 2 advertising-management MVP scope.
- 2026-12-22: Removed the middle homepage `index-inline` slot at the owner's
  direction; retained the footer and detail-page slots and all four settings.
- 2026-12-23: Added and verified a duration modal with per-row add/remove
  shortcuts for approved, non-deleted websites in the staff dashboard.
- 2026-12-23: Added privacy-preserving daily suggestion-period metrics. Website
  activity is presented as occurring during the period, not as suggestion-
  attributed performance; paid-ad analytics remain out of scope.
- 2026-12-24: Added independent optional JavaScript snippets per Yektanet
  placement, rendered under the matching slot with the existing CSP nonce and
  slot/global controls.
