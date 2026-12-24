# Spec: Saved Website Collections

## Problem Statement
The user dashboard lists private saved websites as one flat favorites list, so users cannot group saved websites by topic or purpose.

## User Stories
1. As a registered user, I want to create, rename, and delete private collections inside my saved-websites section, so that I can organize saved websites.
   - Acceptance criteria:
     - [x] Collection names are trimmed, required, limited to 80 characters, and unique per user without case sensitivity.
     - [x] Only the owning user can view, rename, or delete a collection; collection changes require authenticated, CSRF-protected POST requests.
     - [x] Deleting a collection removes only its collection memberships; the user's saved websites remain saved.
2. As a registered user, I want to place a saved website in multiple collections, so that it can be found from each relevant group.
   - Acceptance criteria:
     - [x] A user can assign one of their saved websites to any number of their collections, including none.
     - [x] A saved website can appear in more than one of that user's collections, but duplicate membership in the same collection is prevented.
     - [x] Users cannot add another user's saved website or collection to a membership; invalid or cross-user writes do not change data.
     - [x] Removing a website from a collection does not remove its saved status or membership in other collections.
     - [x] Removing a saved website also removes its collection memberships.
3. As a registered user, I want to browse all saved websites, unassigned saved websites, or one collection, so that collection organization does not hide my saved items.
   - Acceptance criteria:
     - [x] The existing Favorites tab contains All and Unassigned filters plus filters for the user's own collections.
     - [x] All includes every saved website; Unassigned includes saved websites with no memberships; a collection filter includes only that collection's memberships.
     - [x] Existing saved websites remain visible in All and initially have no collection membership.
     - [x] Collection membership is private; public pages and other users cannot see collections, membership, or collection counts.
     - [x] Existing favorite privacy, unavailable-site messaging, bookmark removal, and the dashboard's tab/pane behavior remain intact.
     - [x] Collection forms work with standard POST forms and no JavaScript dependency.

## In Scope / Out of Scope
### In scope
- Private, user-owned collections for existing `WebsiteFavorite` records.
- Multiple collection memberships per saved website.
- Collection create, rename, delete, assignment, and dashboard filtering.
- Preserve the existing saved/favorite behavior and its privacy boundary.

### Out of scope
- Public or shareable collections, nested collections, collection collaboration, or collection analytics.
- Changing favorite eligibility, public website visibility, or favorite lifecycle.

## Assumptions / Open Questions
- The owner selected multiple collection membership, existing favorites left unassigned, and collection management inside the existing Favorites tab.
- Collection names are unique per user without case sensitivity.
- Deleting a collection preserves saved websites by removing only their membership in that collection.
- No open questions.

## Names introduced

| Kind | Name | Naming-law rule |
|---|---|---|
| Glossary term | Collection / «مجموعه» | English identifier; user-facing text is Persian |
| Models | `WebsiteCollection`, `WebsiteCollectionMembership` | English `PascalCase` model names |
| Relations | `website_collections`, `collections`, `memberships`, `collection_memberships`, `website_favorites` | English plural `snake_case` nouns |
| Form names | `WebsiteCollectionForm`, `FavoriteCollectionsForm` | English `PascalCase` form names |
| View and URL names | `create_website_collection`, `update_website_collection`, `delete_website_collection`, `update_favorite_collections` | English `snake_case`; each URL name matches its view |
| URL paths | `dashboard/collections/`, `dashboard/collections/<int:pk>/update/`, `dashboard/collections/<int:pk>/delete/`, `dashboard/favorites/<int:pk>/collections/` | English `kebab-case` path segments |
| Query key | `collection_id` | English `snake_case` request key |
| DOM ids | `collectionFilter`, `createCollectionName`, `favoriteCollections<pk>` | English `camelCase`; JS-read ids exist in the rendered page |
| Constraint names | `unique_user_collection_name`, `unique_collection_favorite` | English `snake_case` database names |

## Revision Notes
- 2026-12-24: Specify private multi-collection organization for saved websites, leaving current favorites unassigned and preserving them when collections are deleted.
