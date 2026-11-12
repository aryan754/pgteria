# PGteria — Database Design & Schema Specification

## 1. Design Standards
- **RDBMS**: PostgreSQL 16+
- **Primary Keys**: UUID v4/v7 (`uuid_generate_v4()` / application-generated UUIDs).
- **Monetary Values**: `NUMERIC(12, 2)` with `CHECK (amount >= 0)` constraints. Floating-point types (`REAL`, `FLOAT`, `DOUBLE PRECISION`) are strictly banned for currency.
- **Timestamps**: `TIMESTAMPTZ` stored in UTC, displayed in `Asia/Kolkata` (`+05:30`).
- **Multi-Tenant Isolation**: Every operational table contains `organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE RESTRICT`.

## 2. All 27 Core Entities

| # | Table Name | Domain | Purpose & Key Constraints |
|---|---|---|---|
| 1 | `organizations` | Identity | Tenant boundary root for each PG business owner. |
| 2 | `users` | Identity | Authenticated accounts (Owners, Managers, Staff, Accountants). |
| 3 | `organization_memberships` | Identity | Links `users` to `organizations` with `role_id`, `scoped_property_ids`, and granular permission overrides. `UNIQUE(organization_id, user_id)`. |
| 4 | `roles` | RBAC | System and custom roles (`OWNER`, `PROPERTY_MANAGER`, `STAFF`, `ACCOUNTANT`). |
| 5 | `permissions` | RBAC | Atomic permission codes (e.g., `property:write`, `payment:record`, `payment:verify`, `complaint:resolve`). |
| 6 | `role_permissions` | RBAC | Many-to-many junction table mapping roles to permissions. |
| 7 | `properties` | Hierarchy | Individual PG sites (e.g., *Sunrise PG Kothrud*, *Elite Stay Hinjewadi*). `UNIQUE(organization_id, code)`. |
| 8 | `buildings` | Hierarchy | Wings/blocks within a property. `UNIQUE(property_id, code)`. |
| 9 | `floors` | Hierarchy | Floors inside a building (`floor_number`, `floor_name`). `UNIQUE(building_id, floor_number)`. |
| 10 | `rooms` | Hierarchy | Rooms on a floor (`SINGLE`, `DOUBLE`, `TRIPLE`, `FOUR_SHARING`, `CUSTOM`). `UNIQUE(floor_id, room_number)`. |
| 11 | `beds` | Hierarchy | Individually allocatable beds (`AVAILABLE`, `RESERVED`, `OCCUPIED`, `MAINTENANCE`, `INACTIVE`). `UNIQUE(room_id, bed_label)`. |
| 12 | `tenants` | Tenancy | Master tenant profile and KYC reference (`ACTIVE`, `PENDING_ADMISSION`, `NOTICE_PERIOD`, `CHECKED_OUT`, `INACTIVE`). |
| 13 | `tenancies` | Tenancy | Active or historical stay contract linking `tenant_id` to `bed_id`. Partial unique index ensures `<= 1` `ACTIVE` tenancy per bed. |
| 14 | `admissions` | Tenancy | Transactional admission workflow record, terms snapshot, and confirmation metadata. |
| 15 | `checkout_records` | Tenancy | Final settlement calculation, notice compliance, damage/dues deductions, and deposit refund status. |
| 16 | `rent_obligations` | Finance | Accrual ledger entries (`RENT`, `ELECTRICITY`, `LATE_FEE`, `OTHER`) due for a tenancy period. |
| 17 | `payments` | Finance | Append-only cash/UPI/bank receipts with `idempotency_key` and `verification_status` (`RECORDED`, `VERIFIED`, `REVERSED`). |
| 18 | `payment_allocations` | Finance | Junction entity allocating one payment across multiple `rent_obligations` or multiple partial payments to one obligation. |
| 19 | `refunds_or_adjustments` | Finance | Credit notes, payment reversals, damage deductions, and deposit refunds (preserves immutability of historical rows). |
| 20 | `security_deposits` | Finance | Dedicated liability ledger tracking deposit collection, deductions, and refund settlements separately from rental revenue. |
| 21 | `food_menus` | Operations | Daily meal schedules (`BREAKFAST`, `LUNCH`, `SNACKS`, `DINNER`) per property and date. `UNIQUE(property_id, menu_date, meal_type)`. |
| 22 | `announcements` | Operations | Property-scoped operational broadcasts with `published_at` and `expires_at`. |
| 23 | `complaints` | Operations | Maintenance tickets (`PLUMBING`, `ELECTRICAL`, `CLEANING`, `FOOD`, `WIFI`, `FURNITURE`, `SECURITY`, `OTHER`). |
| 24 | `complaint_comments` | Operations | Chronological status transitions and internal staff resolution notes. |
| 25 | `notifications` | Platform | In-app notification inbox with extensible delivery channels (`IN_APP`, `EMAIL`, `WHATSAPP`). |
| 26 | `audit_logs` | Security | Immutable append-only log recording actor, action, entity, `before_state`, `after_state`, IP, and request ID. |
| 27 | `uploaded_files` | Storage | Metadata for private S3/MinIO objects (KYC documents, property photos, menu images, receipts). |

## 3. Critical PostgreSQL Constraints & Indexes

```sql
-- 1. Prevent double active occupancy on the same bed at the database level
CREATE UNIQUE INDEX uq_tenancies_one_active_per_bed
ON tenancies (bed_id)
WHERE status = 'ACTIVE';

-- 2. Prevent a tenant from holding two simultaneous active tenancies unless explicitly allowed
CREATE UNIQUE INDEX uq_tenancies_one_active_per_tenant
ON tenancies (tenant_id)
WHERE status = 'ACTIVE';

-- 3. Prevent duplicate payment submissions via Idempotency-Key per organization
CREATE UNIQUE INDEX uq_payments_org_idempotency
ON payments (organization_id, idempotency_key);

-- 4. Row-Level Security (Defense-in-Depth)
ALTER TABLE properties ENABLE ROW LEVEL SECURITY;
CREATE POLICY org_isolation_properties ON properties
    USING (organization_id = current_setting('app.current_org_id', true)::uuid);
```
