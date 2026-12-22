# Changelog
Unreleased; no version or production release published.
## Proposed P0 governance increment
- Introduce SEMP, engineering assessment, requirements registry, traceability, risk register, architecture decisions, threat model, review templates and governance validation.
- Preserve existing Python/SQLite domain prototype.
## Foundation candidate (PR #1)
- Tenant, venue, table, guest, reservation and cancellation core; six tests; Python 3.11–3.13 CI. MIT license in candidate; owner confirmation of license selection pending before merge.

## Proposed P0 PostgreSQL experiment (#9)
- Separate synthetic PostgreSQL feasibility schema and seven opt-in real database tests, CI service workflow, traceability and explicit mutable-context trust limitation. No application or license changes.

## Proposed P0 staff authorization experiment (#11)
- Default-deny staff role and venue policy, guarded local reservation operations, 12 new test methods and ADR-003. No production identity, public API or licence change.

## Proposed P0 persistent membership experiment (#13)
- Separate PostgreSQL membership schema, limited executor operations, bounded reservation list, scoped cancellation and audit in one transaction, revocation lock test and ADR-004. No public API or release.
