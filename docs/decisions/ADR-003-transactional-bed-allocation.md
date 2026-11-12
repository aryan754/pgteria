# ADR-003: Pessimistic Locking & Partial Unique Index for Bed Allocation
- **Status**: Accepted
- **Context**: Two property managers might simultaneously attempt to admit different tenants into the same available bed.
- **Decision**: Use `SELECT ... FOR UPDATE` on the `beds` row inside the admission transaction AND a PostgreSQL partial unique index `WHERE status = 'ACTIVE'` on `tenancies(bed_id)`.
- **Consequences**: Double allocation is mathematically impossible under concurrent load.
