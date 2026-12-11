# Spec: Site-Wide Interface Redesign

## Problem Statement
Every WebJin page needs a cohesive responsive visual refresh based on the supplied WebJin mockups, while retaining existing content, permissions, and interactions.

## User Stories

1. As a visitor, I want the homepage to present search, featured and recent websites, categories, and popular tags clearly, so that I can discover approved listings on desktop or mobile.
   - Acceptance criteria:
     - [ ] Search, autocomplete suggestions, category/tag filters, featured listings, and pagination retain their existing URLs and behavior.
     - [ ] Only approved, non-deleted websites are shown as public listings.
     - [ ] The responsive layout places results before filters on narrow screens and keeps the filters keyboard-operable.
     - [ ] All displayed content comes from current Django context; no mock listing or count is shown.
2. As a visitor or registered user, I want a readable website detail page, so that I can understand the listing and use its existing actions.
   - Acceptance criteria:
     - [ ] The page retains approved media, title, URL, category/tags, country, description, owner-contact privacy, and public statistics.
     - [ ] Edit, favorite, share/copy, report, rate, and review controls keep their existing routes, methods, CSRF tokens, and authentication rules.
     - [ ] Related websites and advertisements retain their existing approved-content and reserved-slot behavior.
     - [ ] Trashed and non-approved pages keep existing role-based visibility and lifecycle behavior; no unverified “verified” badge or invented content is added.
3. As staff, I want the management dashboard to use the refreshed visual system, so that I can continue moderation and administration without losing any existing workflow.
   - Acceptance criteria:
     - [ ] Website status tabs, search/filter, bulk actions, edit/status/delete modals, reports, contact inbox, media review, categories, tags, advertising settings, and trash/restore controls remain available and operable.
     - [ ] Existing staff-only access, POST/CSRF requirements, AJAX selectors, modal IDs, and response behavior remain unchanged.
     - [ ] Dashboard data and empty states use live view context rather than reference/mockup values.
4. As a registered user, I want a dashboard organized into clear panels, so that I can manage my websites, favorites, deleted websites, and reviews.
   - Acceptance criteria:
     - [ ] All current dashboard sections and data remain accessible through keyboard-operable navigation.
     - [ ] Website removal, favorite removal, review deletion, and eligible restore actions retain their existing POST forms and CSRF tokens.
     - [ ] Restore controls remain available only when the current ownership/deletion-actor rules permit them.
     - [ ] Website status, Jalali dates, Persian digits, and private-favorite messaging remain accurate.
5. As a visitor or account holder, I want the refreshed pages to remain usable across themes and screen sizes, so that the redesign does not make existing flows harder to use.
   - Acceptance criteria:
     - [ ] The refreshed system covers the homepage, detail, staff and user dashboards, about, FAQ, terms, contact, login, registration, submission/edit/success, and error pages.
     - [ ] Shared navigation, page surfaces, typography, controls, tables, footer, spacing, and responsive behavior use the same design tokens on pages rendered through either base template.
     - [ ] The site uses the bundled Vazirmatn font and existing system/light/dark theme behavior; it adds no external font or script origin.
     - [ ] New inline scripts are not introduced; all existing CSP nonce requirements remain satisfied.
     - [ ] Layouts reflow without horizontal page overflow at mobile widths; focus states, reduced-motion behavior, and Persian RTL formatting remain available.

## In Scope / Out of Scope

### In scope
- Visual and template-structure updates to all visitor-facing and authenticated pages, including the homepage, detail, staff and user dashboards, about, FAQ, terms, contact, login, registration, submission/edit/success, and error pages.
- Shared navigation, footer, base layout, palette/theme variables, typography, controls, and responsive styles.
- Reuse of existing view contexts, routes, forms, theme support, static assets, and interaction handlers.
- Small presentation tests for critical navigation and preserved actions.

### Out of scope
- New business rules, routes, models, lifecycle transitions, SEO-analysis services, or staff permissions.
- Replacing existing dashboard actions with mockup-only controls or adding fabricated listing, verification, or statistics data.
- Broad accessibility conformance claims or unrelated cleanup of existing template/JavaScript drift.

## Assumptions / Open Questions

- The supplied files are visual references, not production templates. Their placeholder data, external Google Fonts import, and demo-only JavaScript are not copied.
- No separate staff-management mockup was supplied. The staff dashboard will use the shared visual system inferred from the detail, home, and user-dashboard references while retaining its current navigation and controls.
- Existing application behavior is the source of truth when it differs from a static reference.
- Open questions: none blocking the defined acceptance criteria.

## Names introduced

| Kind | Name | Naming-law rule |
|---|---|---|
| Spec file | `site-wide-ui-redesign.md` | Lowercase kebab-case filename |
| Template/CSS classes | `website-detail-page`, `home-page`, `user-dashboard-page`, `admin-dashboard`, `admin-dashboard-heading` | English lowercase kebab-case |
| Dashboard tab IDs | `mySitesTab`, `mySitesPanel`, and matching tabs/panels | English camelCase DOM IDs; each trigger targets an existing rendered panel |
| Base layout classes | `site-main`, `site-shell` | English lowercase kebab-case |

## Revision Notes

- 2026-12-11: Expanded from the four primary pages to the whole site; both base templates now use the shared design system.
