# ADR-001: Modular Monolith over Microservices for MVP
- **Status**: Accepted
- **Context**: PGteria requires strong ACID transactions across admissions, bed status transitions, rent obligation creation, and initial payment allocation.
- **Decision**: Build a modular monolith in FastAPI + SQLAlchemy 2.0 with strict domain service boundaries rather than distributed microservices.
- **Consequences**: Zero distributed transaction (2PC/Saga) complexity for bed allocation; straightforward future extraction of notification or AI modules via domain events.
