# Spec: Contact Management and SEO Dashboard Access

## Problem Statement
Staff lack contact-message triage in the custom dashboard, authenticated visitors must enter their username again on the contact form, and the SEO checker link does not reliably grant dashboard staff access to the checker.

## User Stories

1. As staff, I want a contact inbox in the custom admin dashboard, so that I can review and triage messages without switching to a separate administration interface.
   - Acceptance criteria:
     - [ ] Only staff users can access the contact inbox and its mutation endpoints; anonymous and non-staff requests cannot read or modify messages.
     - [ ] The inbox lists contact date, sender name, email, subject, spam status, and a concise message preview; selecting a row exposes the full message.
     - [ ] Staff can search by name, email, and message content, and filter by spam status and subject.
     - [ ] Staff can set a message's existing spam status to OK or Spam and can delete a message; each change uses POST with CSRF protection and confirms the result in Persian.
     - [ ] Search/filter/sort values and status counts display using Persian digits and Jalali dates.
     - [ ] Message triage does not silently send replies, block future messages from the sender, or alter the contact form's submission behavior.
2. As an authenticated user, I want my username prefilled and non-editable on the contact form, so that the message is associated with my account name without retyping.
   - Acceptance criteria:
     - [ ] The contact form displays the authenticated user's username in the name field, and the control is not editable.
     - [ ] The server stores the authenticated username regardless of a forged posted name value.
     - [ ] The name field accepts the full supported username length; the database column is expanded if required.
     - [ ] Anonymous visitors retain an editable name field and existing validation.
3. As staff, I want the SEO checker link in the custom dashboard to open a working checker with the dashboard's staff access rules, so that I can inspect and edit SEO metadata.
   - Acceptance criteria:
     - [x] The dashboard link resolves to the installed `django-check-seo` checker and opens its page successfully for a staff user admitted to the custom dashboard.
     - [x] The checker’s keyword-edit request works for staff with POST and CSRF; non-staff users cannot open the checker or mutate its data.
     - [x] Checker failures are shown explicitly; the dashboard must not present a broken link as a working feature.

## In Scope / Out of Scope

### In scope
- Contact inbox as a section of the existing custom admin dashboard.
- Search/filter, message detail, spam-status triage, and staff-only deletion.
- Authenticated username prefill with server-side enforcement.
- Fixing access and route behavior for the existing SEO checker integration.

### Out of scope
- Email replies or outbound message delivery from the dashboard.
- Blocking or suppressing future messages based on a contact's spam status.
- Replacing Django admin or the existing `django-check-seo` package.
- Public access to contact records or moderation status.

## Assumptions / Open Questions

- Owner selected staff inbox triage: list/search/filter, view message, mark OK/Spam, delete.
- Owner selected local implementation when no suitable package exists; no package or source is to be published to a cloud service without separate explicit approval.
- Existing `Contact.spam_status` values are reused; adding a separate handled/replied state is not required.
- Existing `Contact.name` has a 20-character limit, while Django usernames may be longer; expand its capacity if needed to store the username exactly.
- The SEO checker is already installed. An observed anonymous request to `/django-check-seo/` redirects to `/admin/login/`; the package also applies its own permission requirement. Staff access must be reconciled with the custom dashboard's staff policy.
- Open questions: none blocking the defined acceptance criteria.

## Names introduced

| Kind | Name | Naming-law rule |
|---|---|---|
| Dashboard section | `manage-contacts` | kebab-case for the section target |
| Contact query | `contact_query` | English `snake_case` context/query key |
| Contact status | `spam_status` | Reuse existing English `snake_case` model field |

## Revision Notes

- 2026-12-03: Owner selected a custom staff inbox with search/filter, full message view, OK/Spam triage, and delete; authenticated usernames are prefilled and enforced server-side; missing packages default to a local implementation.
- 2026-12-05: Verified staff access to the SEO checker and CSRF-protected keyword editing for staff, with non-staff access denied.
- 2026-12-06: Keep current contact-form feedback and inbox behavior; plan staff email replies for a future phase after sender configuration, reply policy, and delivery/error handling are defined.
