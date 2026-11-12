# Changelog

## [1.0.0] — 2026-11-13
### Added
- **Phase 0**: Complete system architecture, 27-entity normalized PostgreSQL schema, Mermaid ER diagram, API v1 specification, RBAC permission matrix, and ADRs (`ADR-001` to `ADR-004`).
- **Phase 1**: Multi-tenant organization registration, user authentication, Argon2/PBKDF2 password hashing, RBAC enforcement (`OWNER`, `PROPERTY_MANAGER`, `STAFF`, `ACCOUNTANT`), and immutable audit logging.
- **Phase 2**: 5-tier infrastructure hierarchy (`Property -> Building -> Floor -> Room -> Bed`) with real-time derived occupancy engine.
- **Phase 3**: Tenant management, KYC metadata references, transactional admission with bed locking, and atomic checkout settlement.
- **Phase 4**: `NUMERIC(12, 2)` INR rent obligations, manual payment recording, partial & multi-obligation payment allocations, separate security deposit liability ledger, and audited reversals.
- **Phase 5**: Daily food menus, property-scoped announcements, complaint ticket workflow, and in-app notifications.
- **Phase 6**: Owner executive dashboard, monthly revenue & collection analytics, and property-wise occupancy comparisons.
- **Phase 7**: Automated verification suite covering all 7 critical business rule scenarios, Docker Compose orchestration, and GitHub Actions CI pipeline.
