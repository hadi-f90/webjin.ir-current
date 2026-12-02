# Spec: Phase 1 Dashboard Options

## Problem Statement
Staff need clearer moderation context and an auditable reason when rejecting a website.

## User Stories
1. As staff, I want to see website rating and report counts in moderation tables, so that I can review the listing with relevant context.
   - Acceptance criteria:
     - [ ] Pending, approved, and rejected tables show the total rating count and unresolved report count for each website.
     - [ ] Missing counts show `۰` using the existing Persian number filter.
     - [ ] Counts do not expose any private or non-public information.
2. As staff, I want to enter a rejection reason from the status-confirmation modal, so that the reason is stored when a listing is rejected.
   - Acceptance criteria:
     - [ ] Rejecting through a status endpoint requires a non-empty Persian or English text reason.
     - [ ] A missing reason returns HTTP 400 with JSON `{"status":"error", "message":"..."}`.
     - [ ] A successful rejection stores `rejection_reason` and leaves the lifecycle in `rejected`.
     - [ ] Approving or returning a website to pending clears the rejection reason.
     - [ ] The rejected table displays the stored reason or a concise `ثبت نشده است` fallback.
3. As the owner, I want staff email notifications to remain optional, so that no email dependency is introduced into Phase 1.
   - Acceptance criteria:
     - [ ] No staff notification email is sent or required by the current implementation.
     - [ ] Email configuration remains outside the Phase 1 closing gate.

## In Scope / Out of Scope
- In scope: rating/report columns, rejection reason storage and display, rejection reason validation.
- Out of scope: staff notification email delivery, owner-facing rejection emails, bulk moderation.

## Assumptions / Open Questions
- The rejection reason is an operational moderation note and a public listing note; no separate role restrictions are needed beyond the staff-only AJAX contract.
- No migration to an owner notification system is required.
- Open questions: none.

## Names introduced
| Kind | Name | Naming-law rule |
|---|---|---|
| Model field | `rejection_reason` | English `snake_case`; TextField |
| JSON key | `rejection_reason` | English `snake_case` |
| Context/DOM field | `rejectionReasonField` | English `camelCase` for DOM id |

## Revision Notes
- 2026-12-02: Owner selected dashboard columns and rejection reason; staff email notification remains optional and deactivated.
