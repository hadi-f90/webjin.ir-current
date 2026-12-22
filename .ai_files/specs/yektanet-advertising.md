# Spec: Yektanet Advertising Slots

## Problem Statement
WebJin needs clearly disclosed Yektanet network advertising placements that
do not replace or alter organic website discovery.

## User Stories
1. As a visitor, I want advertised content to be clearly labeled, so that I
   can distinguish it from organic listings.
   - Acceptance criteria:
     - [x] Reserved ad surfaces include a visible Persian `تبلیغ` label.
     - [x] Ad surfaces do not modify website ranking, ratings, or relevance.
     - [x] Yektanet is loaded only with the existing approved CDN origins.
2. As a visitor, I want ad surfaces to preserve page stability, so that content
   does not shift unexpectedly as advertisements load.
   - Acceptance criteria:
     - [x] Wide ad slots reserve at least 90 pixels by default.
     - [x] Rectangle ad slots reserve at least 250 pixels by default.
     - [x] Mobile overrides retain reserved height.
3. As staff, I want Yektanet script and placement integration to remain
   maintainable, so that network ad assets can be changed without layout
   rewrites.
   - Acceptance criteria:
     - [x] The loader remains in the shared base-template head include.
     - [x] Slots use reusable template partials and namespaced `data-ad-slot`
       values.
     - [x] Staff can update or disable the JavaScript through
       `manage-advertising`.
     - [x] Staff can independently enable or disable each of the four existing
       Yektanet placements; all placements default to enabled and the global
       script switch remains independent.
     - [x] The homepage does not mount `index-inline`; its setting is retained.
       The homepage footer and both detail-page placements remain mounted.

## In Scope / Out of Scope
- In scope: Yektanet loader, reserved public discovery/detail/footer surfaces,
  disclosure labels, CLS reservation, staff script configuration, and
  independent controls for `index-inline`, `detail-inline`, `detail-sidebar`,
  and `footer-inline`. `index-inline` is not currently mounted on the homepage;
  its control is retained.
- Out of scope: WebJin-owned ad inventory, pricing, campaigns, subscriber
  promotion requests, and paid placement analytics.

## Assumptions / Open Questions
- Yektanet account-level native placement configuration determines whether a
  reserved slot receives an advertisement.
- No open questions block the template integration.

## Names introduced
| Kind | Name | Naming-law rule |
|---|---|---|
| Template partial | `_ad_slot.html` | Template is a `_`-prefixed snake_case partial |
| CSS class | `ad-slot`, `ad-slot-wide`, `ad-slot-rectangle` | CSS classes use kebab-case |
| Data attribute | `data-ad-slot` | Lowercase kebab-case frontend data attribute |
| Boolean fields | `is_index_inline_enabled`, `is_detail_inline_enabled`, `is_detail_sidebar_enabled`, `is_footer_inline_enabled` | English `snake_case`; boolean uses `is_` |

## Revision Notes
- Initial template and disclosure-slot integration.
- 2026-12-22: Added independent staff controls for the existing Yektanet slots;
  they default to enabled and do not change global script execution policy.
- 2026-12-22: Removed the middle homepage `index-inline` slot at the owner's
  direction; retained the footer and detail-page slots and all four settings.
