# PGteria — Core Business Rules & Invariants

## 1. Infrastructure & Bed Occupancy Rules
- **BR-01 (Single Occupant Invariant)**: A bed can have at most one `ACTIVE` tenancy at any point in time.
- **BR-02 (Dynamic Room Capacity)**: Room capacity (`total_active_beds`), occupied count (`occupied_beds`), and available count (`available_beds`) are computed dynamically from child `beds` where `status != 'INACTIVE'`.
- **BR-03 (Non-Allocatable Bed States)**: Beds with status `OCCUPIED`, `MAINTENANCE`, `RESERVED` (for another admission), or `INACTIVE` cannot be allocated during admission.
- **BR-04 (Gender Policy Enforcement)**: A tenant with gender `FEMALE` cannot be admitted into a `MALE_ONLY` property or room, and vice versa (`CO_ED` properties check room-level gender policy).
- **BR-05 (Atomic Admission)**: Confirming an admission atomically creates the `tenancies` row, creates the `admissions` record, creates initial `rent_obligations` and `security_deposits` ledger rows, optionally records and allocates the initial payment, transitions the bed to `OCCUPIED`, and writes an `audit_logs` entry. Any failure rolls back all changes.
- **BR-06 (Atomic Checkout & Bed Release)**: A bed remains `OCCUPIED` during `NOTICE_PERIOD` and checkout calculation. Only when checkout is finalized (`status = 'COMPLETED'`) does the tenancy close (`CHECKED_OUT`) and the bed transition to `AVAILABLE` (or `MAINTENANCE` if flagged for deep cleaning).

## 2. Financial & Ledger Rules
- **BR-07 (INR Decimal Precision)**: All amounts are stored and calculated using `Decimal` (`NUMERIC(12, 2)`) with `ROUND_HALF_UP`.
- **BR-08 (Deposit Separation)**: Security deposits are tracked in `security_deposits` as a refundable liability and are strictly excluded from rental revenue metrics.
- **BR-09 (Partial & Multi-Obligation Payments)**: A single payment of `₹12,000` can be split across `Rent (₹8,500)` and `Security Deposit Top-up (₹3,500)` via `payment_allocations`, or a `₹9,000` rent obligation can be settled across two partial payments (`₹5,000` Cash + `₹4,000` UPI).
- **BR-10 (Immutable Ledger & Reversals)**: Recorded payments cannot be updated or deleted to change their amount. Mistakes require creating a `REVERSAL` or `ADJUSTMENT` record with a mandatory reason and audit log entry.
