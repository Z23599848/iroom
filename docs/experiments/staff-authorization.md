# EXP-0002 — Staff authorization and venue-scoped reservations
P0 risk reduction only; #11, stacked on #10/#8/#1. Requirements SEC-001, FUNC-G01, FUNC-G02, ARCH-001. Proposed role matrix (not accepted production policy).
| Permission | Owner (tenant-wide) | Manager (assigned venue) | Host (assigned venue) | Read-only (assigned venue) |
|---|---|---|---|---|
| Reservation read | yes | yes | yes | yes |
| Reservation create/cancel | yes | yes | yes | no |
| Staff management | yes | no | no | no |
| Venue management | yes | yes | no | no |
Owner rights never cross tenant memberships. Directory is the authoritative source of membership and tenant-owned venues; access checked on every facade call. Missing/unknown/inactive membership, unrecognized permission, mismatch or unavailable directory cannot grant access. There is no implicit administrator role or client-supplied role. Test directory is synthetic, not persistent. TrustedSubject is an interface marker constructed by trusted code, NOT authenticated identity or a signed credential. Python callers with arbitrary execution can instantiate it. No HTTP or token/password implementation.
## Verification
Run python -m unittest discover -s tests -v (12 new test methods, including all 20 role/permission combinations, tenant/venue scoping, revocation, missing subject, forbidden writes, directory failure, multi-tenant membership, conflict/rebooking and foreign record IDs). Existing PostgreSQL lab remains independent and must pass. Tests exercise real SQLite Store but use an in-memory membership fixture, not an identity provider or real database identity integration. No product acceptance.
## Residual risks
Directory lookup and mutations are not atomic; revocation races and connection lifecycle require a real transaction strategy. Prototype cancellation scans all venue reservations and relies on immutable venue assignment, not fit for production. P1 must implement scoped atomic UPDATE, bounded list pagination, authoritative membership/venue checks, session validation and audit, secure error mapping, no arbitrary SQL and database RLS. No CRM permissions or staff/venue mutation implementation; those permissions are proposed policy only. No new dependencies, deployment or real guest data.
