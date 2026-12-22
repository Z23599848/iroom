# STRIDE threat model — candidate
Assets: guest identity/preferences, reservation integrity, availability, consent, staff roles, payment tokens, provider secrets, audit logs, code/build artifacts. Actors: external unauthenticated clients, malicious tenant/staff, compromised provider/CI contributor. Boundaries: browser/API, tenant scope, DB roles, provider callbacks, CI and release.
| STRIDE | Scenario | Planned mitigation | Residual / verification |
|---|---|---|---|
| S | forged identity or webhook | established auth/session, signed callbacks, replay control | high; negative auth/webhook tests #2/#5 |
| T | double booking or altered tenant ID | atomic constraints, RLS, server tenant context | prototype overlap tested only; DB contention tests #2/#3 |
| R | staff denies change | append-only audit, actor/time/correlation ID | high; audit integrity tests #2 |
| I | cross-tenant CRM leak or sensitive logs | scope every query, RLS, redaction, retention | critical; cross-tenant and privacy tests #2/#4 |
| D | flood booking endpoint, lock contention | limits, timeouts, bounded queues, recovery | high; load/fault tests #6 |
| E | staff privilege escalation or poisoned CI | default deny RBAC, least privilege, pinned actions, review | critical; authorization and supply-chain review #2/#7 |
Prototype local synthetic only. No real card storage. Minimize sensitive dietary data; require lawful basis/retention/export/erasure review for applicable jurisdictions. Provider failures must not silently charge or double book. Security reporting via SECURITY.md. Threat model reviewed each new trust boundary.
## P0 experiment #9
EXP-0001 tests a restricted login and transaction-local tenant context. The login can deliberately change its custom setting; this is not protection against arbitrary SQL or compromised app credentials. Composite FK checks may disclose information through errors. Keep database inaccessible to untrusted clients; authenticated backend and parameterized operations, scoped context, sanitized errors and pool reset tests remain mandatory. No reduction in production risk claimed.
## P0 experiment #11
EXP-0002 adds a proposed staff permission matrix and tenant/venue policy, tested on synthetic identity/membership fixtures and SQLite. TrustedSubject is not authentication; a trusted adapter must construct it, and raw Store remains callable internally. Revocation races, real persistent directory, authentication, transactional authorization, bounded reads, audit and error mapping remain open. No production risk reduction claimed.
## P0 experiment #13
EXP-0003 evaluates function grants, restricted owner/executor, persistent membership locks and atomic cancellation audit. Executor can still assert another actor; do not expose credentials or SQL to clients. No combined RLS in this experiment, no production identity, no admin-proof audit, no denied-attempt audit. Lock duration/availability and real migration remain risks.