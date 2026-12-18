# Architecture decision records

## ADR-001: Modular monolith

**Decision:** One local Python application with domain modules and infrastructure adapters.

**Reason:** A local-first product does not yet justify deployment complexity or networked service boundaries. Interfaces keep future replacement possible.

## ADR-002: SQLite for initial persistence

**Decision:** SQLite with WAL, foreign keys, migrations, and repository boundaries.

**Reason:** It provides zero-admin local persistence and transactions. It is not the later multi-user server database.

## ADR-003: Deterministic core before AI

**Decision:** Validate, normalize, deduplicate, and hard-filter before model calls; keep score components explicit.

**Reason:** Cost, reproducibility, traceability, and safe degradation.

## ADR-004: Human authority for hiring

**Decision:** No automated reject/hire decision or opaque probability score.

**Reason:** The product is decision support; evidence may be incomplete and consequences belong to humans.

## ADR-005: Optional external AI

**Decision:** API key configuration does not imply consent. External processing is off until explicitly enabled.

**Reason:** Resumes contain sensitive personal data. Offline deterministic operation must remain available.

## ADR-006: Local UI is not a multi-tenant service

**Decision:** Streamlit binds locally for the initial release; add authentication and access control before any shared deployment.

**Reason:** Local-first simplicity does not provide tenant isolation.
