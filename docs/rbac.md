# PGteria — Authentication & Role-Based Access Control (RBAC)

## 1. Multi-Tenant Security Model
Every authenticated request carries a short-lived JWT access token (`15m` expiry) and an `X-Organization-ID` header (or default organization claim).
The backend authorization dependency executes four mandatory checks on every request:
1. **Token Integrity & Revocation Check**: Verifies JWT signature and checks Redis blocklist for logged-out tokens.
2. **Active Organization Membership**: Queries `organization_memberships` for `(user_id, organization_id, is_active=True)`.
3. **Property Scope Verification**: If the user role is `PROPERTY_MANAGER` or `STAFF` with `scoped_property_ids`, verifies the target `property_id` is in their allowed scope.
4. **Permission Matrix Check**: Validates that the user's role or `custom_permissions` grants the required permission code.

## 2. Role Permission Matrix

| Permission Code | OWNER | PROPERTY_MANAGER | STAFF (Configurable) | ACCOUNTANT |
| :--- | :---: | :---: | :---: | :---: |
| `org:manage` | Yes | No | No | No |
| `staff:manage` | Yes | No | No | No |
| `property:create` / `property:deactivate` | Yes | No | No | No |
| `property:read` | All | Assigned Only | Assigned Only | All |
| `hierarchy:manage` (Buildings/Floors/Rooms/Beds) | Yes | Assigned Only | Read-Only | Read-Only |
| `tenant:write` | Yes | Assigned Only | No (View Only) | Read-Only |
| `admission:execute` / `checkout:execute` | Yes | Assigned Only | No | No |
| `payment:record` | Yes | If Authorized | No | Yes |
| `payment:verify` / `adjustment:create` | Yes | No | No | Yes |
| `food:manage` / `announcement:manage` | Yes | Assigned Only | Yes (If Granted) | No |
| `complaint:create` / `complaint:update` | Yes | Assigned Only | Status & Notes | No |
| `reports:financial` | Yes | Scoped Summary | No | Yes |
