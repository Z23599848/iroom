# iRoom
An independent, free and open-source hospitality operations platform. Our goal is functional parity with commercial guest-management systems, including SevenRooms, using original code and public product descriptions. No affiliation with those vendors.

## Current state: foundation (pre-alpha)
This commit provides a runnable Python/SQLite domain prototype, not a production service. It supports separate tenants, venues, tables, guest records, timed table reservations, cancellation and reservation listing. Authentication, a browser UI, integrations and deployment are not implemented. Never enter real guest data into this prototype.

## Run locally
Requires Python 3.11+; no third-party dependencies.
```sh
python -m unittest discover -s tests -v
python -m iroom.demo
```
The demo uses an in-memory database and synthetic guests. See [architecture](docs/architecture.md), [feature parity](docs/parity.md), [roadmap](docs/roadmap.md) and [security](SECURITY.md).

## Philosophy
Self-hostable, no mandatory SaaS account, no paid feature gates in the community software, portable data, accessible tablet-first interface. Hosting, telephony, payment processing and third-party providers may charge their own fees.

License: MIT. Contributions must be original or appropriately licensed.
