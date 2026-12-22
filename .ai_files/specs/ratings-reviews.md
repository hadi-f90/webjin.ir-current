# Spec: Ratings & Reviews

## Problem Statement
Registered users rate (1–5) and review approved websites; aggregates update on the listing.

## User Stories
1. As a logged-in user, I want to rate and update my rating for an approved website, so my latest score is stored once per site (`update_or_create`).
   - Acceptance criteria:
     - [x] The detail page shows five labeled star controls to authenticated users whether or not they have already rated.
     - [x] The current rating is visibly selected and can be changed by submitting another star; one rating row remains for that user and website, and the website aggregate is refreshed.
     - [x] Anonymous users cannot submit ratings; invalid values are rejected and do not alter ratings.
2. As a logged-in user, I want to submit a review text shown when approved.

## In Scope
- `rate_website`, `review_website`, Rating/Review models
- `update_rating()` on Website

## Out of Scope
- Anonymous ratings
- Paid ranking by stars

## Assumptions
- Reviews default `is_approved=True` until a moderation queue is productized

## Open Questions
- Enforce one review per user?
