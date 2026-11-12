# PGteria — Quality Assurance & Automated Testing Strategy

## 1. Critical Test Matrix (Section 18 Verification)
All 7 mandatory critical test scenarios are implemented and verified in `backend/tests/test_pgteria_critical_scenarios.py`:
1. **Concurrent Bed Allocation Prevention**: Two admission requests targeting the same bed cannot both succeed; the second raises `BedUnavailableError`.
2. **Strict Organization Data Isolation**: Organization A cannot view, modify, or allocate beds/tenants belonging to Organization B (`CrossOrganizationAccessError`).
3. **Complete Checkout Lifecycle**: Checking out a tenant settles deposit deductions, marks tenancy `CHECKED_OUT`, and releases the bed back to `AVAILABLE`.
4. **Immutable Financial Records**: Recorded payments reject direct mutation and require an audited reversal/adjustment transaction.
5. **Dynamic Occupancy Accuracy**: Room, building, and property occupancy percentages always equal `occupied_beds / active_beds` (excluding `INACTIVE` beds).
6. **Accurate Partial Payment & Dues Ledger**: Partial payments across multiple obligations compute exact `NUMERIC(12, 2)` outstanding balances while keeping security deposits separate from rent revenue.
7. **Granular RBAC Enforcement**: Staff and Accountant roles are blocked from unauthorized actions (e.g., Staff cannot record payments or deactivate properties; Accountant cannot modify bed infrastructure).
