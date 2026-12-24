# Metrics framework

## Decisions supported

- Decide whether staff-curated homepage suggestions receive meaningful
  exposure and clicks, and whether their configured display duration should
  change.
- Review changes in website activity during a suggestion period without
  claiming those actions were caused by the suggestion.
- Keep suggestion performance separate from Yektanet reporting, organic
  popularity, and any future paid-placement analytics.

## North star and KPI tree

**North star:** curated suggestion-card click-through rate
(`suggestion_clicks / suggestion_impressions`) across eligible periods with at
least one rendered suggestion. It answers whether visible curated cards receive
clicks; it is not unique-user conversion or evidence of downstream impact.

- Exposure: rendered suggestion cards (`suggestion_impressions`) → decision:
  whether the homepage list is being presented.
- Selection: suggestion-card clicks (`suggestion_clicks`) and click-through
  rate → decision: whether titles, order, and duration merit staff review.
- Period activity (not attributed): detail views, approved-review delta,
  rating submissions/changes and net star points, favorite additions/removals
  → decision: what activity coincided with a curated period.
- Data quality: daily rows per active or historical period → stop analysis if
  records are missing or a period's boundaries do not match its controls.

## Funnel interpretation

1. A curated card is rendered on the homepage.
2. A visitor clicks a curated card.
3. Website-page views and interactions are counted separately while the
   suggestion period is active.

Only the first two steps have direct relation to the suggestion UI. Step 3 is
site activity in the same time window; do not calculate it as an attributed
conversion or imply that a specific visitor moved through these steps.

## Event and aggregate dictionary

These are logical event names. The application stores daily counters by
suggestion period rather than individual event rows.

| Event | Aggregate properties | Source | Availability | Privacy / interpretation |
|---|---|---|---|---|
| `homepage_suggestion_impression` | `suggestion_period`, `date`, count | Homepage render of each curated card | Available now | Counts rendered cards, not people or confirmed viewport exposure |
| `homepage_suggestion_click` | `suggestion_period`, `date`, count | CSRF-protected POST from curated card click | Available now | No visitor identifier; distinct from outbound website clicks |
| `website_detail_view` | `suggestion_period`, `date`, count | Existing approved detail-page view increment | Available now | Counts eligible views during the period, not views referred by the suggestion |
| `approved_review_delta` | `suggestion_period`, `date`, signed delta | Staff review approval, unapproval, or deletion of approved review | Available now | Pending reviews excluded; a net delta, not comment text or author identity |
| `rating_submitted` | `suggestion_period`, `date`, count and star points added | New rating submission | Available now | Aggregate stars only; never records the user's selected rating identity |
| `rating_changed` | `suggestion_period`, `date`, count and signed star-point delta | Changed rating submission | Available now | Does not retain prior or new rating per account |
| `favorite_added` / `favorite_removed` | `suggestion_period`, `date`, count | Favorite toggle | Available now | Aggregate counts only; no account identity |

## Scorecard

| Period | Duration | Rendered cards | Clicks | Click-through rate | Detail views* | Approved-review delta* | Ratings / star delta* | Favorites + / -* | Decision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Example | 7 days | 100 | 4 | 4% | 20 | +1 | 3 / +7 | 2 / 0 | Review manually |

`*` Activity during the period, not attributed to the suggestion. Evaluate
click-through rate alongside exposure and period duration; do not use a fixed
success threshold until staff have a baseline and an agreed decision rule.

## What not to track

- User IDs, usernames, IP addresses, user agents, cookies, or cross-session
  identifiers.
- Raw search queries, referrers, or per-click timestamps.
- Pending/rejected reviews as public engagement.
- Ratings, reviews, favorites, or website views as paid-ad results.
- Yektanet impressions/clicks in the curated-suggestion counters.
- Unique visitors or person-level funnels derived from aggregate counters.

## Rollout

1. **Current scope:** daily first-party aggregate counters for each curated
   suggestion period, staff-only history, and explicit non-attribution
   language. Existing suggestions are initialized from their currently stored
   inclusion and expiry timestamps; older renewals and activity are not
   reconstructable.
2. **Later, separately approved:** paid-placement inventory and reporting,
   with its own event definitions, consent/privacy review, and separation from
   organic popularity and suggestion-period activity.

## Migration rollback

If deployment requires rolling back this schema change, run
`python manage.py migrate directory 0014_homepagesuggestionsettings_and_more`.
This drops the new period and daily-metric tables and removes the suggestion
active flag; collected history is lost. Reapplying the migration can only
recreate a period from each suggestion's currently stored timestamps, not the
deleted periods or metrics.
