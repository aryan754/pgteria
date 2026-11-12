# PGteria — System Architecture Document

## 1. Executive Summary & Architectural Style
PGteria is a multi-tenant, owner-facing Paying Guest (PG) Management SaaS platform engineered for independent PG owners and accommodation operators in Pune, Maharashtra, India. 

The system adopts a **Modular Monolith** architecture with strict domain boundaries, backed by **PostgreSQL** as the single transactional source of truth and **Redis** for rate-limiting, session revocation lists, and asynchronous notification dispatch.

### Key Architectural Principles
1. **Strict Organization-Level Multi-Tenancy**: Every domain aggregate belongs to an `organization_id`. Application-level authorization dependencies AND PostgreSQL Row-Level Security (RLS) policies enforce tenant isolation.
2. **Derived Occupancy Invariants**: Room, Floor, Building, and Property occupancy metrics are never stored as mutable counters that can drift. They are derived dynamically from `beds` and active `tenancies`.
3. **Pessimistic Concurrency Control for Bed Allocation**: Admission workflows lock target `beds` rows with `SELECT ... FOR UPDATE NOWAIT` inside ACID transactions, backed by a partial unique index `uq_beds_one_active_tenancy` on `tenancies(bed_id) WHERE status = 'ACTIVE'`.
4. **Immutable Financial Ledger**: All monetary values use `NUMERIC(12, 2)` in INR (`₹`). Payments, rent obligations, allocations, security deposit movements, and reversals are append-only ledger records with mandatory audit trails.
5. **Future-Ready Modular Extensibility**: Domain events (`AdmissionCompleted`, `PaymentRecorded`, `ComplaintCreated`, `MenuPublished`) decouple core transactions from future WhatsApp notifications, AI assistants, Dynamic RAG, and public discovery portals without altering core service contracts.

---

## 2. High-Level Component Topology

```mermaid
graph TB
    subgraph Client_Layer ["Frontend Layer (Next.js 14 App Router + TypeScript)"]
        UI["shadcn/ui + Tailwind CSS Components"]
        RQ["TanStack Query Server State"]
        RHF["React Hook Form + Zod Schemas"]
    end

    subgraph API_Gateway ["FastAPI Modular Monolith (/api/v1)"]
        MW["Security Middleware: CORS, Rate Limiter, Request ID, Audit Context"]
        AUTH["Auth & RBAC Dependency Guard (JWT + Org Membership + Permission Check)"]
        
        subgraph Domains ["Domain Service Modules"]
            D_ORG["Identity & Organization Module"]
            D_PROP["Property & Infrastructure Hierarchy Module"]
            D_TEN["Tenant, Admission & Checkout Module"]
            D_FIN["Rent Ledger, Payments & Deposit Module"]
            D_OPS["Food Menus, Announcements & Complaints Module"]
            D_ANA["Dashboard & Analytics Query Module"]
        end
    end

    subgraph Data_Layer ["Persistence & Infrastructure"]
        PG[("PostgreSQL 16 (ACID + Row-Level Security)")]
        REDIS[("Redis 7 (Rate Limits, Token Blocklist, Job Queue)")]
        S3[("Private Object Storage (Pre-signed Tenant KYC Docs)")]
    end

    UI --> RQ
    RHF --> RQ
    RQ -->|HTTPS REST JSON| MW
    MW --> AUTH
    AUTH --> Domains
    Domains --> PG
    Domains --> REDIS
    D_TEN --> S3
```

---

## 3. Repository & Folder Structure

```text
pgteria/
├── .github/
│   └── workflows/
│       └── ci.yml                      # Automated lint, type-check, pytest, and Playwright pipeline
├── docker-compose.yml                  # Local development orchestration (Postgres, Redis, Backend, Frontend)
├── docker-compose.prod.yml             # Production container orchestration with healthchecks
├── .env.example                        # Documented environment variable template
├── README.md                           # Setup, architecture, migrations, and testing guide
├── CHANGELOG.md                        # Phase-by-phase release log
├── docs/                               # Complete architectural and operational documentation
│   ├── architecture.md
│   ├── database-design.md
│   ├── er-diagram.md
│   ├── api-specification.md
│   ├── rbac.md
│   ├── business-rules.md
│   ├── development-roadmap.md
│   ├── deployment.md
│   ├── testing.md
│   └── decisions/
│       ├── ADR-001-modular-monolith.md
│       ├── ADR-002-multi-tenant-isolation-and-rls.md
│       ├── ADR-003-transactional-bed-allocation.md
│       └── ADR-004-immutable-financial-ledger.md
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   │       └── 0001_initial_pgteria_schema.py
│   ├── app/
│   │   ├── main.py                     # FastAPI application factory & exception handlers
│   │   ├── core/
│   │   │   ├── config.py               # Pydantic Settings environment config
│   │   │   ├── database.py             # SQLAlchemy 2.0 async/sync engine & RLS session hook
│   │   │   ├── security.py             # Argon2id password hashing, JWT creation/verification
│   │   │   ├── rbac.py                 # Role & granular permission enforcement dependencies
│   │   │   └── exceptions.py           # Domain exception hierarchy & RFC 7807 error responses
│   │   ├── models/
│   │   │   └── entities.py             # All 27 normalized SQLAlchemy 2.0 ORM models
│   │   ├── schemas/
│   │   │   └── api_schemas.py          # Strict Pydantic v2 request/response contracts
│   │   ├── repositories/
│   │   │   └── base.py                 # Organization-scoped data access repositories
│   │   ├── services/
│   │   │   ├── property_service.py     # Property -> Building -> Floor -> Room -> Bed logic
│   │   │   ├── tenancy_service.py      # Transactional admission, bed locking, & checkout
│   │   │   ├── finance_service.py      # Obligation generation, payment allocation, reversals
│   │   │   ├── operations_service.py   # Food menus, announcements, complaints, notifications
│   │   │   └── analytics_service.py    # Real-time SQL occupancy & financial aggregations
│   │   └── api/
│   │       └── v1/
│   │           ├── router.py
│   │           └── endpoints/          # Thin REST controllers grouped by domain
│   └── tests/
│       └── test_pgteria_critical_scenarios.py  # Automated verification of all critical rules
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── tsconfig.json
    ├── tailwind.config.ts
    └── src/
        ├── app/                        # Next.js App Router pages (Dashboard, Properties, Tenants, etc.)
        ├── components/                 # Reusable UI & domain components (BedGrid, LedgerTable, etc.)
        ├── hooks/                      # TanStack Query hooks
        ├── lib/                        # API client, Zod validators, RBAC helpers
        └── types/                      # Synchronized TypeScript API interfaces
```

---

## 4. Identified Risks & Engineering Mitigations

| Risk ID | Risk Description | Impact | Engineering Mitigation |
| :--- | :--- | :--- | :--- |
| **R-01** | **Cross-Organization Data Leakage** (Horizontal Privilege Escalation) | Critical | Every table carries `organization_id`. All repository queries require `org_id` from the authenticated membership context, reinforced by PostgreSQL RLS (`app.current_org_id`). |
| **R-02** | **Concurrent Double Allocation of a Bed** | Critical | Admission service acquires a row-level lock (`SELECT ... FOR UPDATE`) on the target `beds` record and enforces a PostgreSQL partial unique index `CREATE UNIQUE INDEX uq_active_bed_tenancy ON tenancies(bed_id) WHERE status = 'ACTIVE'`. |
| **R-03** | **Occupancy Count Drift** | High | Stored counters (`occupied_beds_count`) are prohibited. Occupancy is derived via indexed SQL aggregations over `beds` and `tenancies`. |
| **R-04** | **Floating-Point Rounding Errors & Silent Financial Edits** | Critical | All monetary columns use `NUMERIC(12, 2)`. `payments` and `payment_allocations` are append-only; corrections require `refunds_or_adjustments` entries linked to `audit_logs`. |
| **R-05** | **Duplicate Payment Submissions on Unstable Networks** | High | `POST /api/v1/payments` and `POST /api/v1/admissions` enforce an `Idempotency-Key` header persisted per organization. |
| **R-06** | **Public Exposure of Tenant KYC Documents** | High | Identification documents are stored in private object storage buckets; `uploaded_files` stores metadata only and issues short-lived pre-signed URLs after RBAC verification. |
