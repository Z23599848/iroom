# iRoom
An independent, free and open-source hospitality operations platform. Our goal is functional parity with commercial guest-management systems, including SevenRooms, using original code and public product descriptions. No affiliation with those vendors.

## Current state: foundation (pre-alpha)
The foundation candidate provides a runnable Python/SQLite domain prototype, not a production service. It supports separate tenants, venues, tables, guest records, timed table reservations, cancellation and reservation listing. Authentication, a browser UI, integrations and deployment are not implemented. Never enter real guest data into this prototype.

## Run locally
Requires Python 3.11+; no third-party dependencies.
```sh
python -m tools.validate_governance
python -m unittest discover -s tests -v
python -m iroom.demo
```
The demo uses an in-memory database and synthetic guests. See [architecture](docs/architecture.md), [feature parity](docs/parity.md), [roadmap](docs/roadmap.md) and [security](SECURITY.md).

## Philosophy
Self-hostable, no mandatory SaaS account, no paid feature gates in the community software, portable data, accessible tablet-first interface. Hosting, telephony, payment processing and third-party providers may charge their own fees.

The candidate contains an MIT license; owner confirmation is required before merge. Contributions must be original or appropriately licensed.

## Engineering governance
Start with [AGENTS.md](AGENTS.md), [current checkpoint](CHECKPOINT.md), [SEMP](docs/planning/SEMP.md), [governance](GOVERNANCE.md), [stage roadmap](ROADMAP.md), [requirements](specifications/requirements.json), [RTM](specifications/traceability/rtm.json), [risk register](docs/planning/risks.json) and [standards alignment](docs/compliance/alignment.md). P0 candidate only; no independent acceptance or release. See CONTRIBUTING.md for workflow.

## P0 feasibility experiments
See docs/experiments/postgres-isolation.md and docs/experiments/staff-authorization.md for isolated database and staff authorization experiments. Not production integrations. Standard unit suite includes the local authorization experiment; PostgreSQL is opt-in in its own CI workflow.

See docs/experiments/persistent-membership.md for the real PostgreSQL membership/atomic cancellation experiment. It runs in the existing opt-in PostgreSQL lab, not the default local demo.
