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
4. As staff, I want a distinct optional JavaScript snippet for each advertising
   placement, so that each enabled slot can render its own creative or network
   integration.
   - Acceptance criteria:
     - [x] Staff can configure a separate snippet for `index-inline`,
       `detail-inline`, `detail-sidebar`, and `footer-inline`.
     - [x] Each snippet is emitted only inside its matching rendered slot,
       only when global advertising and that slot are enabled, and never in a
       different slot.
     - [x] Disabling a slot suppresses its slot markup and snippet without
       affecting other enabled placements; disabling global advertising
       suppresses all advertising scripts.
     - [x] Snippets are optional; an empty snippet does not emit an empty
       script element or prevent other slots from rendering.
     - [x] Snippets are inline JavaScript without `<script>` wrappers, emitted
       with the request CSP nonce, and do not expand CSP origins.
     - [x] Only staff can update the global loader, slot snippets, and slot
       controls through the existing CSRF-protected POST endpoint.
     - [x] The existing global Yektanet loader, ad labels, reserved dimensions,
       and homepage placement behavior remain unchanged.

## In Scope / Out of Scope
- In scope: Yektanet loader, reserved public discovery/detail/footer surfaces,
  disclosure labels, CLS reservation, staff script configuration, and
  independent controls for `index-inline`, `detail-inline`, `detail-sidebar`,
  and `footer-inline`, with a distinct optional JavaScript snippet per slot.
  `index-inline` is not currently mounted on the homepage; its control and
  snippet setting are retained for when that placement is mounted.
- Out of scope: WebJin-owned ad inventory, pricing, campaigns, subscriber
  promotion requests, and paid placement analytics.

## Assumptions / Open Questions
- Yektanet account-level native placement configuration determines whether a
  reserved slot receives an advertisement.
- The global script field remains the shared Yektanet loader; slot-specific
  fields contain inline JavaScript snippets without `<script>` wrappers.
- Slot snippets execute only when global advertising and the matching slot
  switch are both enabled; their network requests remain constrained by the
  existing CSP.
- No new per-user advertising identifiers or analytics events are collected.
- No open questions block the template integration.

## Names introduced
| Kind | Name | Naming-law rule |
|---|---|---|
| Template partial | `_ad_slot.html` | Template is a `_`-prefixed snake_case partial |
| Template partial | `_advertising_slot_form.html` | Template is a `_`-prefixed snake_case partial |
| CSS class | `ad-slot`, `ad-slot-wide`, `ad-slot-rectangle` | CSS classes use kebab-case |
| Data attribute | `data-ad-slot` | Lowercase kebab-case frontend data attribute |
| Boolean fields | `is_index_inline_enabled`, `is_detail_inline_enabled`, `is_detail_sidebar_enabled`, `is_footer_inline_enabled` | English `snake_case`; boolean uses `is_` |
| Script fields | `index_inline_script`, `detail_inline_script`, `detail_sidebar_script`, `footer_inline_script` | English `snake_case`; each names one placement |
| Template tag | `advertising_slot_script` | English `snake_case`; returns only the named slot's configured snippet |
| Constant | `ADVERTISING_SLOT_FIELDS`, `SLOT_SCRIPT_FIELDS` | English `UPPER_SNAKE_CASE` constants map the allowed slots to model fields |
| Form helper | `_contains_script_element` | Private Python helper uses English `snake_case` |

## Revision Notes
- Initial template and disclosure-slot integration.
- 2026-12-22: Added independent staff controls for the existing Yektanet slots;
  they default to enabled and do not change global script execution policy.
- 2026-12-22: Removed the middle homepage `index-inline` slot at the owner's
  direction; retained the footer and detail-page slots and all four settings.
- 2026-12-24: Add distinct, optional, CSP-nonced JavaScript snippets for each
  advertising slot while retaining the shared Yektanet loader and independent
  per-slot controls.
