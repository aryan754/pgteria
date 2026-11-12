# PGteria — REST API v1 Specification (`/api/v1`)

## 1. Conventions & Envelope
- **Base Path**: `/api/v1`
- **Authentication**: `Authorization: Bearer <access_token>`
- **Tenant Header**: `X-Organization-ID: <uuid>`
- **Idempotency Header**: `Idempotency-Key: <uuid>` (required on `POST /admissions`, `POST /payments`, `POST /tenancies/{id}/checkout`)
- **Pagination**: `?page=1&page_size=25&sort_by=created_at&sort_order=desc`

## 2. Endpoint Reference

### Authentication & Organization
- `POST /api/v1/auth/register` — Register new Owner user and primary Organization (`201 Created`)
- `POST /api/v1/auth/login` — Authenticate with rate-limiting (`200 OK`)
- `POST /api/v1/auth/refresh` — Rotate refresh token (`200 OK`)
- `POST /api/v1/auth/logout` — Revoke current session token (`204 No Content`)
- `GET /api/v1/auth/me` — Current user profile, active organization memberships, and permissions (`200 OK`)
- `GET /api/v1/organizations/members` / `POST /api/v1/organizations/members` — Staff & RBAC management

### Property Hierarchy
- `GET /api/v1/properties` / `POST /api/v1/properties`
- `GET /api/v1/properties/{property_id}` / `PATCH /api/v1/properties/{property_id}` / `DELETE /api/v1/properties/{property_id}` (deactivates safely if zero active tenancies)
- `GET /api/v1/properties/{property_id}/buildings` / `POST /api/v1/properties/{property_id}/buildings`
- `GET /api/v1/buildings/{building_id}/floors` / `POST /api/v1/buildings/{building_id}/floors`
- `GET /api/v1/floors/{floor_id}/rooms` / `POST /api/v1/floors/{floor_id}/rooms`
- `GET /api/v1/rooms/{room_id}/beds` / `POST /api/v1/rooms/{room_id}/beds`
- `PATCH /api/v1/beds/{bed_id}` — Change status (`AVAILABLE`, `MAINTENANCE`, `INACTIVE`) when not actively occupied

### Tenants, Admissions & Checkouts
- `GET /api/v1/tenants` / `POST /api/v1/tenants`
- `GET /api/v1/tenants/{tenant_id}` / `PATCH /api/v1/tenants/{tenant_id}`
- `POST /api/v1/admissions` — Execute transactional admission & bed allocation (`201 Created`)
- `GET /api/v1/admissions` — List admission records with filters
- `POST /api/v1/tenancies/{tenancy_id}/checkout` — Calculate dues, apply deposit deductions, close tenancy, and release bed (`200 OK`)

### Financial & Ledger
- `GET /api/v1/obligations` / `POST /api/v1/obligations`
- `GET /api/v1/payments` / `POST /api/v1/payments`
- `GET /api/v1/payments/{payment_id}` / `POST /api/v1/payments/{payment_id}/verify` / `POST /api/v1/payments/{payment_id}/reverse`
- `GET /api/v1/tenants/{tenant_id}/ledger` — Complete rent ledger, security deposit balance, and net dues

### Operations & Analytics
- `GET /api/v1/food/menus` / `POST /api/v1/food/menus` / `PATCH /api/v1/food/menus/{menu_id}`
- `GET /api/v1/announcements` / `POST /api/v1/announcements`
- `GET /api/v1/complaints` / `POST /api/v1/complaints` / `PATCH /api/v1/complaints/{complaint_id}`
- `GET /api/v1/dashboard/overview` / `GET /api/v1/dashboard/financial-summary` / `GET /api/v1/dashboard/occupancy-summary`
