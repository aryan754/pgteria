# ADR-002: Shared-Schema Multi-Tenancy with Organization ID + PostgreSQL RLS
- **Status**: Accepted
- **Context**: Hundreds of independent PG owners in Pune will use PGteria simultaneously, managing multiple properties each.
- **Decision**: Enforce `organization_id` on every domain table, scope all repository queries by the authenticated organization context, and enable PostgreSQL Row-Level Security (RLS) policies per session.
- **Consequences**: Defense-in-depth guarantees that even an application query bug cannot leak another owner's data.
