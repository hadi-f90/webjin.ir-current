# Spec: Compact UI Redesign

## Problem Statement
WebJin's public, account, and staff pages use inconsistent layouts and excess spacing; the supplied RTL wireframes define a compact visual system that must be applied without losing existing workflows.

## User Stories
1. As a visitor, I want the home page and navigation to use a compact, responsive RTL layout, so that I can search and browse websites efficiently.
   - Acceptance criteria:
     - [x] Search suggestions, category and tag filters, featured websites, approved website cards, pagination, reserved ads, and empty states remain available and preserve their existing URLs and query parameters.
     - [x] At narrow widths, website results appear before the collapsible category/tag filters.
2. As a visitor, I want a compact website detail page, so that I can evaluate a website and use its existing actions without losing context.
   - Acceptance criteria:
     - [x] Approved media, category/tags, country, rating and review counts, view count, creation date, owner-contact privacy, and report privacy retain their current visibility rules.
     - [x] Detail thumbnails and screenshots are centered, responsive, and limited to 90% of their column width with a 480px maximum.
     - [x] Existing edit/restore, visit, favorite, share, report, rate, review, related-website, and advertising interactions remain operable through their current routes and POST forms.
3. As a visitor or registered user, I want compact forms and account pages, so that submission, contact, authentication, editing, favorites, website management, deletion/restore, and review management remain straightforward.
   - Acceptance criteria:
     - [x] Existing CSRF tokens, captcha, validation errors, optional-details toggle, tag suggestions, AJAX enhancement, and non-JavaScript POST behavior remain intact.
     - [x] The user dashboard continues to show only the current user's records and keeps existing deletion and restore permission checks.
4. As a staff member, I want the dashboard's dense controls presented in a consistent, scannable layout, so that existing moderation and management work remains available.
   - Acceptance criteria:
     - [x] Website status tabs, search/filter, bulk selection, category/tag management, reports, deleted websites, contact inbox, media review, advertising settings, and their existing modals/AJAX endpoints remain present and usable.
5. As a visitor, I want all pages to share compact RTL chrome and theme behavior, so that navigation and presentation remain consistent.
   - Acceptance criteria:
     - [x] Public, account, staff, static, success, and error pages use the same Persian RTL base, bundled typography, responsive navigation, footer, and system/light/dark theme behavior.
     - [x] Existing ad slots, SEO metadata, structured data, keyboard focus, and accessible text alternatives are retained.
     - [x] Submission success text does not promise email notifications that are not implemented.

## In Scope / Out of Scope
### In scope
- Apply the supplied wireframes' compact spacing, cards, listing/detail patterns, common navigation/footer, and responsive RTL presentation across existing Django templates.
- Consolidate public page inheritance on the existing directory base while preserving template blocks and functionality.
- Keep current server-side behavior, data visibility, routes, and progressive enhancement unchanged.

### Out of scope
- New business behavior, data/model changes, route changes, moderation policy changes, new dashboard capabilities, or external frontend dependencies.
- Replacing existing dashboard tabs/modals or simplifying away any current feature.

## Assumptions / Open Questions
- The supplied HTML is a visual reference, not a source of mock data or new behavior. Existing Django data and permission rules remain authoritative.
- The same compact visual language applies to public, account, staff, static, and error pages; the staff dashboard remains information-dense.
- No blocking questions.

## Names introduced

| Kind | Name | Naming-law rule |
|---|---|---|
| Django base template | `directory/base.html` | Keep one public base template; template filenames use `snake_case.html`. |
| CSS listing components | `website-list-card`, `website-list-row`, `website-list-media`, `website-list-image`, `website-list-content`, `website-list-title`, `website-list-description`, `website-list-meta` | Project CSS classes use lowercase `kebab-case`. |
| CSS detail components | `compact-card`, `detail-header`, `detail-meta`, `detail-screenshot`, `detail-actions`, `share-actions`, `website-statistics-list`, `contact-inline`, `review-item` | Project CSS classes use lowercase `kebab-case`. |
| CSS shared chrome | `page-shell`, `message-stack`, `navbar-theme`, `footer-theme`, `footer-mini`, `footer-brand`, `footer-links` | Project CSS classes use lowercase `kebab-case`. |

## Revision Notes
- 2026-12-11: Initial spec based on the supplied all-pages and website-detail wireframes; existing routes and workflows are the source of truth.
- 2026-12-11: Completed and verified against the directory/contact regression suite (269 tests), targeted UI cases, Django checks, and naming checks.
