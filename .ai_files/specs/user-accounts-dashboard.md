# Spec: User Accounts & Dashboard

## Problem Statement
Users register/login and manage their submissions and reviews.

## User Stories
1. As a visitor, I want register/login/logout.
2. As a user, I want a dashboard of my websites and reviews.
3. As an owner, I want to edit my website and know whether it needs re-approval.
4. As staff, I want to search, filter, inspect, and activate or deactivate user accounts from the admin dashboard.
   - Acceptance criteria:
     - [x] Staff can search by username, email, first name, and last name; filter by active state and account role; and paginate results.
     - [x] Selecting a user shows their account details, status, role, and website/review counts.
     - [x] Returning from user details clears the selected user, preserves list filters/page, and leaves only the user panel active.
     - [x] Staff can activate or deactivate ordinary accounts using a CSRF-protected POST action; account records and associated content are retained.
     - [x] The action cannot change the current staff account, another staff account, or a superuser account.
     - [x] Non-staff cannot access the user management view or status action.

## In Scope
- Auth views, `user_dashboard`, `edit_website`, delete own site/review
- Staff user search, filters, profile details, and reversible activation controls in `admin_dashboard`

## Out of Scope
- OAuth/SSO
- Public profiles (Phase 3)
- Hard-deleting accounts or changing staff/superuser privileges

## Assumptions
- Any edit of an approved website through the owner-facing edit page → `pending` again. Staff dashboard edits preserve the current moderation status.
- Staff may manage active state only for ordinary accounts; content is not deleted when an account is deactivated.

## Names introduced

| Kind | Name | Naming-law rule |
|---|---|---|
| View/context names | `managed_users`, `user_page_obj`, `user_query`, `user_status_filter`, `user_status_choices`, `user_role_filter`, `user_role_choices`, `selected_user`, `is_dashboard_overview` | English `snake_case` |
| Query/form keys | `user_query`, `user_status`, `user_role`, `user_page`, `user`, `is_active` | English `snake_case` |
| URL name and view | `update_user_status` | English `snake_case`; URL name matches the action view |
| URL path | `admin-dashboard/user/<int:pk>/status/` | English `kebab-case` path segments |
| Dashboard section | `manage-users` | Reuse existing kebab-case section target |
| DOM ids | `userQuery`, `userStatusFilter`, `userRoleFilter`, `selectedUserHeading` | English `camelCase` |

## Revision Notes

- 2026-12-22: Add staff user management with account search, filters, details, and reversible status controls; exclude hard deletion and privilege changes.
