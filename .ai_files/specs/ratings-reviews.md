# Spec: Ratings & Reviews

## Problem Statement
Registered users rate (1–5) and review approved websites; aggregates update on the listing.

## User Stories
1. As a logged-in user, I want to rate and update my rating for an approved website, so my latest score is stored once per site (`update_or_create`).
   - Acceptance criteria:
     - [x] The detail page shows five labeled star controls to authenticated users whether or not they have already rated.
     - [x] The current rating is visibly selected and can be changed by submitting another star; one rating row remains for that user and website, and the website aggregate is refreshed.
     - [x] Anonymous users cannot submit ratings; invalid values are rejected and do not alter ratings.
2. As a logged-in user, I want to submit a review, so that staff can review it before public display.
   - Acceptance criteria:
     - [x] A new review is stored with `is_approved=False` and is not shown publicly until staff approval.
     - [x] After submission, the user is told in Persian that the review awaits approval.
     - [x] The author can see the review's approval state on the detail page and user dashboard.
     - [x] Existing approved reviews remain approved.
3. As staff, I want to search, filter, inspect, approve, hide, and delete reviews in the dashboard, so that I can moderate public comments.
   - Acceptance criteria:
     - [x] The dashboard provides a paginated review list searchable by review text, username, and website title, with approved/pending filters.
     - [x] Selecting a review shows its full text, author, website, date, and approval state.
     - [x] Staff can approve or hide a review and delete it using POST with CSRF protection; non-staff cannot access these actions.
     - [x] Only approved reviews appear on public detail pages and in public review counts.

## In Scope
- `rate_website`, `review_website`, Rating/Review models
- Staff review moderation in the custom admin dashboard
- `update_rating()` on Website

## Out of Scope
- Anonymous ratings
- Paid ranking by stars

## Assumptions
- New reviews remain hidden until staff approval; existing approved reviews are not changed

## Open Questions
- Enforce one review per user?

## Names introduced

| Kind | Name | Naming-law rule |
|---|---|---|
| Context/query keys | `review_query`, `review_status`, `review_page`, `selected_review`, `review_page_obj`, `review_status_filter`, `review_status_choices`, `pending_review_count` | English `snake_case` |
| URL names | `update_review_approval`, `delete_review` | English `snake_case`, matching action names |
| Dashboard section | `manage-content` | Reuse existing kebab-case section target |
| DOM ids | `reviewQuery`, `reviewStatusFilter` | English `camelCase` |
| Review query key | `review` | English `snake_case` |

## Revision Notes

- 2026-12-22: Add staff review moderation and hold new reviews for approval; preserve existing approved reviews.
