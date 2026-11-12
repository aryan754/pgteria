# ADR-004: Append-Only Financial Ledger with Separate Security Deposit Accounting
- **Status**: Accepted
- **Context**: PG owners need trustworthy rent collection records, partial payment tracking, and refundable security deposit accounting.
- **Decision**: Use `NUMERIC(12, 2)` across `rent_obligations`, `payments`, `payment_allocations`, `security_deposits`, and `refunds_or_adjustments`. Prohibit in-place edits of payment amounts; require reversal entries with `audit_logs`.
- **Consequences**: Complete auditability and zero distortion of monthly rental revenue by refundable security deposits.
