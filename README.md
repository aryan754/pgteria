# PGteria — Multi-Tenant PG Management SaaS Platform

PGteria is a commercial-grade, multi-tenant Paying Guest (PG) Management SaaS platform built for independent PG owners and accommodation businesses in Pune, Maharashtra, India.

## Key Capabilities
- **Multi-Property & 5-Level Physical Hierarchy**: Manage multiple PG properties, buildings, floors, rooms (`Single`, `Double`, `Triple`, `Four Sharing`, `Custom`), and individually tracked beds (`Available`, `Occupied`, `Reserved`, `Maintenance`, `Inactive`) under a single Owner account.
- **Transactional Admissions & Checkouts**: Pessimistic bed locking and partial unique constraints prevent double allocation; atomic checkout computes unpaid dues, damage deductions, and refundable security deposits before releasing the bed.
- **INR Financial Ledger (`NUMERIC(12, 2)`)**: Manual payment tracking (`Cash`, `UPI`, `Bank Transfer`), partial payments across multiple rent obligations, idempotency protection, audited reversals (zero silent edits), and strict separation of refundable security deposits from rental revenue.
- **Daily Operations**: Daily meal schedule publication (`Breakfast`, `Lunch`, `Evening Snacks`, `Dinner`), property announcements, and priority-tracked maintenance complaints.
- **Granular RBAC & Organization Isolation**: Built-in `OWNER`, `PROPERTY_MANAGER`, `STAFF`, and `ACCOUNTANT` roles with property-scoped access and defense-in-depth organization isolation.

## Technology Stack
- **Frontend**: Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, shadcn/ui, Lucide Icons, TanStack Query, React Hook Form, Zod.
- **Backend**: Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic.
- **Database & Infrastructure**: PostgreSQL 16 (with Row-Level Security), Redis 7, Docker Compose, GitHub Actions CI.

## Running Automated Tests
```bash
cd backend
PYTHONPATH=. python3 -m unittest discover -s tests -p "test_*.py" -v
```
