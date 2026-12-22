# Spec: Public Discovery / Search

## Problem Statement
Visitors need reliable, safe discovery of approved websites through filters,
recommendations, pagination, and detail-page actions.

## User Stories
1. As a visitor, I want to browse, search, and filter approved websites, so that
   I can find relevant listings.
   - Acceptance criteria:
     - [x] Index results contain only approved, non-deleted websites.
     - [x] Category, tag, and text-search filters can be combined; pagination
       preserves the active filter query.
     - [x] Empty result, category, and tag states remain inside the directory
       page chrome and provide a clear way back to all websites.
     - [x] The recommendation block is hidden whenever a non-empty category,
       tag, or search filter is active.
     - [x] Homepage discovery uses horizontal category/tag chips and a
       responsive website-card grid while preserving combined filters, approved
       media, recommendations, ads, empty states, and pagination.
2. As a visitor, I want a balanced set of homepage recommendations, so that
   discovery is not based only on random selection.
   - Acceptance criteria:
     - [x] With no active category, tag, or search filter, show at most six
       unique, approved, non-deleted websites.
     - [x] Selection balances up to two random, two recent, and two
       highest-rated websites; duplicate entries are removed and available
       eligible sites fill any remaining slots.
     - [x] Recent means most recently submitted (`created_at`); rating order is
       average rating, then rating count, then submission time.
     - [x] No sponsored or paid placement is introduced by this change.
3. As a visitor, I want usable page navigation, so that I can move through
   larger result sets without losing filters.
   - Acceptance criteria:
     - [x] Keep the existing 12-results-per-page limit.
     - [x] Show first, previous, nearby page numbers, next, and last controls as
       applicable; use an elided range for large page counts.
     - [x] The current page is identified accessibly and page numbers use the
       Persian display filter.
4. As a visitor, I want website details and related listings to remain useful
   when contact data is missing.
   - Acceptance criteria:
     - [x] Do not render blank owner-name or email rows.
     - [x] Respect `hide_owner_info`; if neither contact value is available and
       contact information is not hidden, show a concise empty state.
     - [x] Prefer shared-tag related websites, then fill remaining slots by
       category; exclude the current, unapproved, and deleted website.
5. As a registered user, I want rating, review, and report actions to give clear
   feedback.
   - Acceptance criteria:
     - [x] Rating, review, and report writes require POST and authentication.
     - [x] Invalid ratings and invalid review/report submissions show a Persian
       error message instead of silently redirecting.
     - [x] Existing duplicate rating/report state and empty review state remain
       clear; users can identify rating controls with assistive technology.
     - [x] Approved detail pages with Persian slugs render for authenticated
       users, and rating, review, and report actions resolve to their routes.
6. As a visitor, I want live search suggestions to display submitted text
   safely, so that suggestions work under the site's CSP.
   - Acceptance criteria:
     - [x] The index inline script carries the per-response CSP nonce.
     - [x] Suggestion titles and types are rendered as text; the script does not
       interpolate server data into `innerHTML`.
7. As a visitor, I want to share a public website, so that I can send its
   canonical page to other people.
   - Acceptance criteria:
     - [x] The public detail page offers a copy-link control and announces
       success or failure accessibly.
     - [x] Telegram, WhatsApp, and X share links include the canonical page URL;
       the page title is URL-encoded where supported.
     - [x] Share controls are not rendered for deleted or non-indexable details.
8. As a visitor or website owner, I want detail-page actions to use recognizable
   icons without losing their accessible names, so that controls stay compact
   and understandable across screen sizes.
   - Acceptance criteria:
     - [x] Action controls use decorative matching icons and retain Persian
       accessible names and tooltips.
     - [x] Short visible action labels appear beside the icons on narrow
       screens; desktop keeps the compact icon treatment.
     - [x] Informational text and rating values remain visible, and each rating
       control exposes its value accessibly.

## In Scope / Out of Scope
- In scope: Phase 1.4 discovery, empty states, filters, pagination, contact
  fallbacks, rating/review/report feedback, safe search suggestions, and public
  detail-page sharing and responsive icon-first detail actions, plus the
  compact responsive homepage discovery layout.
- Out of scope: paid/sponsored placements, new ranking models, view counts,
  SEO metadata, and new database fields.

## Assumptions / Open Questions
- The owner approved a temporary balanced blend of random, recent, and
  highest-rated recommendations. Random selection remains bounded to a recent
  candidate pool to avoid shuffling the full website table.
- `created_at` is the available recency proxy; the model has no approval
  timestamp.
- Sponsored or advertised listings may replace this policy only after the
  Phase 2 monetization and disclosure decisions are approved.
- Share targets are Telegram, WhatsApp, and X; the copy control has a fallback
  for browsers without the Clipboard API.
- No open questions.

## Names introduced
| Kind | Name | Naming-law rule |
|---|---|---|
| Related name | `websites` | Plural `snake_case` reverse relation |
| Template context key | `page_range` | English `snake_case` |
| DOM id | `reportHeading` | English `camelCase` |
| DOM id | `copyWebsiteLink`, `shareStatus` | English `camelCase`; action/entity/element and accessible status |
| Data attribute | `data-copy-url` | kebab-case; mirrors the JavaScript dataset key |
| Responsive display utility | `d-md-none` | Existing Bootstrap utility; visible labels are limited to narrow viewports |
| Template partial | `_paginator.html` | English `snake_case.html`; partial starts with `_` |
| CI workflow file | `phase-one-smoke.yml` | English lowercase kebab-case |

## Revision Notes
- 2026-11-24: Owner selected a temporary blend of random, recent, and rated
  recommendations; future sponsored/advertised placements remain out of scope.
- 2026-11-24: Added measurable Phase 1.4 discovery and accessibility criteria.
- 2026-12-05: Added and verified canonical-link copy and Telegram, WhatsApp, and X sharing on public detail pages.
- 2026-12-05: Converted detail-page action labels to accessible icon-first controls with narrow-screen text labels; informational content and rating values remain visible.
- 2026-12-22: Replaced the homepage's sidebar discovery layout with compact horizontal filters and responsive cards while retaining existing discovery behavior and media.
