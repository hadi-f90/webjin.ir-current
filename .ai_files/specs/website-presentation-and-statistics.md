# Spec: Website Presentation and Statistics

## Problem Statement
Website cards and detail pages lack dependable visual assets and country context, while owners and staff lack consistent, privacy-respecting listing statistics and the site theme does not follow the operating-system preference.

## User Stories

1. As a visitor, I want a website's approved thumbnail, favicon, screenshot, and country shown consistently on its card and detail page, so that I can recognize and evaluate it before visiting.
   - Acceptance criteria:
     - [ ] Cards and detail pages show the same current, staff-approved thumbnail/screenshot and favicon, with accessible text alternatives and a graceful fallback when an asset is missing or fails.
     - [ ] A fetched favicon is cached in WebJin storage and remains hidden until staff approval; staff can reject or remove it. Visitor browsers do not directly request a third-party favicon.
     - [ ] Website owners may upload optional thumbnail and screenshot images. Staff may upload, approve, reject, or remove assets.
     - [ ] A monthly screenshot capture is available for approved websites. A new capture is private until staff approves it; a failed capture or rejected replacement does not remove the currently approved image.
     - [ ] Remote capture rejects loopback, private, link-local, and otherwise non-public destinations, revalidates redirects and DNS results, and never exposes server-side credentials.
     - [ ] Uploaded and captured content is validated as an image, constrained by configured size/dimension limits, and stored outside source-controlled static files.
     - [ ] Accepted images are resized/compressed into display-appropriate derivatives; source uploads are retained only as needed for moderation and reprocessing.
     - [ ] Below-the-fold thumbnails and screenshots use native lazy loading and reserve rendered dimensions to prevent layout shift.
     - [ ] Country suggestions use the website host's resolved public IP and domain/ccTLD, never a visitor IP. Suggestions are not treated as verified fact.
     - [ ] The submitter may suggest or change the country; staff may correct or clear it. A suggested country is not shown publicly until staff confirms it.
     - [ ] A confirmed country displays its flag emoji plus localized country name as text; unknown country is omitted.
     - [ ] The existing website lifecycle remains unchanged: an owner edit of an approved website returns it to pending; staff edits preserve status.
2. As a staff member, I want detailed per-website statistics in moderation and management views, so that I can assess engagement and prioritize review.
   - Acceptance criteria:
     - [ ] Staff website rows show average rating, rating count, approved review count, unresolved report count, cumulative public detail-page view count, and created date.
     - [ ] Pending, rejected, and deleted websites do not accrue public views and remain excluded from public assets and public statistics.
     - [ ] Existing values with no activity render as Persian zero or the existing empty-state convention; dates use Jalali display formatting.
3. As a website submitter/owner, I want a compact statistics summary for each of my websites, so that I can understand its reach and engagement.
   - Acceptance criteria:
     - [ ] The authenticated owner's dashboard lists average rating, rating count, approved review count, cumulative view count, and created date for each owned website.
     - [ ] Report counts and report contents are never exposed to owners or other visitors.
     - [ ] A detail page shows a compact public summary of average rating, rating count, approved review count, cumulative view count, and created date. It does not show report counts.
     - [ ] Public cards are not expanded with the full statistics set in this feature.
     - [ ] A public view is one successful GET of an approved, non-deleted website detail page. Each eligible load counts, including repeat loads; this is not a unique-visitor metric.
     - [ ] Requests by authenticated staff or the authenticated owner/submitter do not increment the view count. Anonymous requests count, including an owner's anonymous requests because anonymous ownership cannot be reliably identified without additional tracking.
     - [ ] No visitor IP address, account identity, fingerprint, or per-view event record is stored for this aggregate counter.
     - [ ] Concurrent eligible requests do not lose increments.
4. As a visitor, I want the site to follow my device's light/dark preference while allowing an explicit choice, so that the interface is comfortable in my environment.
   - Acceptance criteria:
     - [ ] With no saved override, the site follows `prefers-color-scheme` and updates when the system preference changes.
     - [ ] A visitor can choose system, light, or dark mode; an explicit choice persists across page loads and overrides the system until returned to system mode.
     - [ ] Theme controls expose an accessible name and current choice and work with keyboard input.
5. As a visitor with color-vision or other access needs, I want essential information to remain understandable without relying on color alone, so that I can use the directory reliably.
   - Acceptance criteria:
     - [ ] Status, errors, and selected states use text and/or icon/shape cues in addition to color.
     - [ ] Interactive controls have visible keyboard focus and remain operable without a pointer.
     - [ ] Core text and controls meet WCAG 2.2 AA contrast requirements in light and dark themes.
     - [ ] Respect `prefers-reduced-motion` for non-essential interface transitions.
     - [ ] A broader WCAG 2.2 AA audit (including screen-reader, zoom/reflow, and cognitive accessibility) is tracked as a later accessibility phase; this feature does not claim complete accessibility conformance.
6. As a visitor on a narrow screen, I want the suggested and main website lists to appear before the categories/tags panel, so that I can discover websites without first scrolling past filters.
   - Acceptance criteria:
     - [ ] At narrow viewport widths, the search, suggestions (when present), and main website list are visible before the categories/tags panel.
     - [ ] A clearly labeled, keyboard-operable control expands/collapses the categories/tags filter panel; desktop sidebar behavior remains available at wider widths.
     - [ ] Expanding or collapsing filters does not discard the current search, selected category/tag, or pagination state.

## In Scope / Out of Scope

### In scope
- Cached and staff-approved favicon, owner/staff image uploads, thumbnails, and optional website screenshots.
- Monthly self-hosted screenshot capture with a staff approval/removal workflow and SSRF protections.
- Country suggestions from website host IP/domain, staff-confirmed country display, and accessible flag/name presentation.
- Aggregated listing statistics on staff dashboard, owner dashboard, and website detail.
- Operating-system theme mode plus persistent light/dark override.
- Practical color-blindness-friendly and keyboard/contrast improvements described above.
- Mobile-first ordering of suggestions/results before a collapsible category/tag filter panel.
- Compressed derivatives, lazy-loaded below-the-fold images, and stable image dimensions.

### Out of scope
- Public-card statistics beyond existing rating display.
- Public or owner-visible report counts.
- Unique-user analytics, visitor identity collection, IP storage, fingerprinting, or third-party analytics.
- Automatic publication of unreviewed country suggestions, screenshots, or owner-uploaded media.
- A third-party screenshot/geolocation service.
- Full accessibility conformance audit and comprehensive accommodations; defer to a later roadmap phase.

## Assumptions / Open Questions

- Owner confirmed monthly screenshot refresh; a candidate image remains hidden until staff approval, and capture failures preserve the approved image.
- Owner confirmed country suggestion order: website host public IP, then domain/ccTLD; owner or staff may change the suggestion, and staff confirmation is required before public display.
- Owner confirmed statistics should be detailed for staff and compact for owners and public detail pages. Reports remain staff-only.
- Owner confirmed view counts are page-load counts and exclude staff plus authenticated owners/submitters. Anonymous loads count.
- Existing `easy-thumbnails` can be used for image resizing; it does not fetch favicons or capture websites. PyPI's `django-hitcount` 1.3.5 was last published in 2022 and is not selected. Prefer a first-party aggregate counter over adding a stale dependency or storing per-visitor hit records.
- Country IP suggestions require a locally available country geolocation dataset; when unavailable, the workflow falls back to domain/ccTLD suggestion or manual selection without blocking submission.
- Monthly capture can be invoked by the deployment scheduler/cron using a bounded management command; production scheduling and storage configuration are deployment tasks.
- Open questions: none blocking the defined acceptance criteria.

## Names introduced

| Kind | Name | Naming-law rule |
|---|---|---|
| Website metric | `view_count` | English `snake_case`; count field is `<thing>_count` |
| Country field | `country_code` | English `snake_case`; store a stable country code |
| Country provenance | `country_source` | English `snake_case`; enum values remain English |
| Website media concepts | `thumbnail`, `screenshot`, `favicon` | English domain nouns; field/model names use `snake_case` |
| Theme preference | `system`, `light`, `dark` | English enum values; preserve existing theme surface |
| Statistics UI | `website_statistics` | English `snake_case` context/concept name |

## Revision Notes

- 2026-12-03: Owner selected owner/staff uploads plus monthly automatic screenshots with staff approval; website-host IP/domain country suggestions with user/staff correction; detailed staff statistics and compact owner/detail statistics; system/light/dark theme; practical accessibility now and broader audit later.
