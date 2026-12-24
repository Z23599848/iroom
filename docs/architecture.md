# Architecture
## Proposed production design (not implemented)
Tablet-first React/TypeScript PWA and guest booking widget -> versioned API -> modular Python service -> PostgreSQL. Background jobs via transactional outbox and durable worker; optional Redis for cache and realtime fanout. Docker Compose for self-hosting, with reverse proxy and TLS. Keep adapters separate for payments, POS/PMS, mail, SMS, telephony and channels. A modular monolith keeps operational costs low; split components only with evidence.

## Domain boundaries
Identity/membership; tenant/group and venues; inventory/floor/shift; reservations and availability; CRM and consent; waitlist; payments/events; campaigns; analytics; integration adapters.

## Data invariants
Tenant is the isolation boundary. Every venue, guest, table, booking and job belongs to a tenant. Enforce composite foreign keys and production PostgreSQL row-level security in addition to service authorization. Guests can span venues only inside their tenant. Reservations hold UTC half-open time intervals; venue IANA timezone defines local service dates. Prevent overlaps transactionally, including concurrent writers. Production needs table-combination allocation, idempotency and exclusion constraints. Store currency in integer minor units. Audit sensitive mutations and isolate analytics from unnecessary PII.

## Prototype
Python standard library and SQLite. BEGIN IMMEDIATE serializes writers per database; active table overlaps are checked inside the transaction. Tenant identity is caller supplied, so never expose the core directly. No web server yet. The prototype is a behavioral baseline, not a production database migration.
