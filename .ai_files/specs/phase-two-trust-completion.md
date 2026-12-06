# Spec: Phase 2 Trust and Account Features

## Problem Statement
WebJin needs private saved websites, consistent status moderation, trustworthy public information pages, and shared site chrome on error pages, while preserving the existing country, statistics, and contact-feedback behavior.

## User Stories

1. As staff, I want to change one or more website statuses with an optional reason, so that moderation remains efficient without requiring a note for every decision.
   - Acceptance criteria:
     - [x] Staff can approve or reject one or more non-deleted websites through POST-only dashboard actions (`test_approve_website`, `test_reject_website`, `test_bulk_website_status_approval`, `test_story_1_bulk_website_rejection_allows_optional_reason`).
     - [x] A rejection reason is optional for both single and bulk status changes; submitted reasons are trimmed and stored, and an omitted reason is stored as an empty string (`test_story_1_reject_endpoint_allows_an_empty_reason`, `test_story_1_reject_website_allows_optional_reason`, `test_story_1_reject_website_trims_supplied_optional_reason`, `test_story_1_bulk_rejection_trims_a_supplied_reason`).
     - [x] Approving a website clears any prior rejection reason (`test_approve_website`, `test_update_status`).
     - [x] Invalid statuses, malformed identifiers, and empty selections return the existing JSON error contract without changing records (`test_story_1_bulk_status_rejects_invalid_input_without_changes`).
     - [x] Anonymous and non-staff AJAX requests receive HTTP 403 JSON; staff requests require CSRF (`test_story_1_bulk_status_rejects_anonymous_and_non_staff_requests`, `StaffAjaxCsrfTests.test_staff_ajax_endpoints_reject_posts_without_csrf_token`).
2. As a visitor, I want error pages to retain the public site navigation and footer, so that I can recover or continue browsing.
   - Acceptance criteria:
     - [x] The 401, 403, 404, and 500 pages extend `directory/base.html`, render one valid document body, and include the shared navigation and footer (`ErrorHandlingTests.test_story_2_error_pages_extend_shared_directory_chrome`).
     - [x] Each page keeps its status-specific Persian message and provides only valid, named recovery links (`ErrorHandlingTests.test_story_2_error_pages_extend_shared_directory_chrome`).
3. As a registered user, I want to save, list, and remove favorite websites, so that I can return to them later.
   - Acceptance criteria:
     - [x] Only authenticated users can add or remove a favorite; mutations are POST-only and CSRF-protected (`test_story_3_logged_in_user_can_save_and_remove_favorite`, `test_story_3_favorite_requires_csrf`).
     - [x] A user can favorite only an approved, non-deleted website; an existing favorite can be removed even if its website is no longer public (`test_story_3_anonymous_or_unapproved_favorite_creation_is_denied`, `test_story_3_user_can_remove_favorite_of_a_website_no_longer_public`).
     - [x] A user sees only their own favorites in the user dashboard; other users and public pages do not see favorite membership or counts (`test_story_3_favorites_are_private_to_the_saving_user`).
     - [x] The dashboard links to currently public favorites, identifies unavailable saved items without exposing their hidden listing details, and allows their removal (`test_story_3_user_can_remove_favorite_of_a_website_no_longer_public`).
     - [x] Duplicate favorites for the same user and website are prevented by a database constraint (`test_story_3_favorites_are_unique_per_user_and_website`).
4. As a visitor, I want confirmed country information and reliable website statistics, so that I can evaluate a listing without seeing unverified or private data.
   - Acceptance criteria:
     - [x] A confirmed country displays its flag as decorative to assistive technology and its Persian country name as accessible text; an unknown or unconfirmed country is omitted (`test_story_4_country_is_public_only_after_staff_confirmation`).
     - [x] Staff see rating average/count, approved review count, public detail view count, creation date, and unresolved report count in website management tables (`test_story_4_admin_dashboard_statistics_include_staff_only_report_count`).
     - [x] Owners and public detail visitors see rating average/count, approved review count, public detail view count, and creation date; report counts remain staff-only (`test_story_4_detail_statistics_show_approved_reviews_and_keep_reports_private`, `test_story_4_owner_dashboard_lists_website_statistics`).
     - [x] Public detail view counts increase only for eligible GET requests to approved, non-deleted websites and do not store visitor identities (`test_story_4_public_detail_get_increments_aggregate_count`, `test_story_4_authenticated_owner_does_not_increment_count`, `test_story_4_staff_does_not_increment_count`, `test_story_4_pending_website_does_not_accrue_public_views`, `test_story_4_non_get_and_deleted_detail_requests_do_not_increment_views`).
5. As a visitor, I want accurate About, FAQ, Terms, contact feedback, and footer links, so that I can understand the directory and use its contact channel.
   - Acceptance criteria:
     - [x] About, FAQ, and Terms are reachable through named routes and contain factual Persian descriptions of current submission, moderation, rating/review/report, and contact behavior (`test_story_5_about_page_uses_contact_form_only`, `test_story_5_terms_page_matches_current_behavior`, `test_story_5_faq_page_and_footer_links_render`).
     - [x] The About page points to the contact form and does not promise an unpublished email address or describe reviews as verified (`test_story_5_about_page_uses_contact_form_only`).
     - [x] Terms explain that approval is not a guarantee of a website's quality or safety and accurately disclose that owner contact information may be public unless hidden (`test_story_5_terms_page_matches_current_behavior`).
     - [x] The shared footer links to About, FAQ, Terms, and Contact and contains no stale hard-coded year or unsupported contact promise (`test_story_5_faq_page_and_footer_links_render`).
     - [x] Contact form success and validation failures continue to provide visible feedback through AJAX and ordinary POST; messages are stored for staff review, with no email reply promised (`ContactFormFeedbackTests.test_story_5_ajax_invalid_fields_and_captcha_return_field_errors`, `test_story_5_ajax_success_saves_once_and_queues_visible_message`, `test_story_5_html_invalid_post_rerenders_form_with_errors`, `test_story_5_html_success_post_redirects_and_queues_success_message`).

## In Scope / Out of Scope

### In scope
- Optional rejection reasons across single and bulk staff status actions.
- Shared public chrome for all four error pages.
- Private per-user website favorites and dashboard management.
- Public FAQ page and completion of About, Terms, footer, and contact feedback.
- Verification of the existing confirmed-country and website-statistics implementation.

### Out of scope
- Staff email replies to contact messages; plan this for a future phase after sender configuration, reply policy, and delivery/error handling are defined.
- Public favorite lists or favorite counts.
- Unverified country publication, unique-visitor analytics, or public report counts.
- New contact email delivery or claims that a response will arrive by email.

## Assumptions / Open Questions

- Owner decision (2026-12-06): rejection reasons are optional for both single and bulk status changes.
- Owner decision (2026-12-06): retain current contact form success/error feedback and defer staff email replies to a future phase.
- Favorites are private by default and only currently public websites are linkable from the dashboard.
- Open questions: none blocking.

## Names introduced

| Kind | Name | Naming-law rule |
|---|---|---|
| Model | `WebsiteFavorite` | English `PascalCase` model name |
| User reverse relation | `website_favorites` | English plural `snake_case` noun |
| Website reverse relation | `favorites` | English plural `snake_case` noun |
| Constraint | `unique_website_favorite` | English `snake_case` database name |
| View and URL name | `toggle_favorite_website` | English `snake_case` action; URL name equals view name |
| URL path | `website/<persian_slug:slug>/favorite/` | English path segments; URL path is kebab-case |
| Request field | `return_to` | English `snake_case` request key |
| View and URL name | `faq` | English `snake_case` page name; URL name equals view name |
| URL path | `faq/` | English lowercase URL path |
| Template | `faq.html` | English `snake_case` template name |

## Revision Notes

- 2026-12-06: Initial spec for the requested Phase 2 features; includes owner decisions on optional rejection reasons and deferred staff contact replies.
