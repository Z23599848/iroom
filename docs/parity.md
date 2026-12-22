# Public capability inventory
Research date: 2026-12-22. This is a black-box product capability analysis; no private endpoints, proprietary assets or source code were inspected. Public descriptions do not establish every workflow or exact behavior. Each feature needs independent acceptance tests. Status: Prototype, Planned, or External (provider approval required).

| ID | Capability | Status | Acceptance target |
|---|---|---|---|
| R01 | Reservation ledger and cancellation | Prototype | Create, cancel, list; reject overlapping active table reservations |
| R02 | Availability, shifts, pacing, capacity, booking windows | Planned | Correct timezone-aware slots, party sizes, turn times, channel quotas |
| R03 | Reschedule, confirmation, cancellation policies, no-shows | Planned | Atomic changes; no double bookings |
| R04 | Branded multilingual booking widget and guest self-service | Planned | Accessible booking and signed change/cancel links |
| R05 | Waitlist, walk-ins, ETA and automatic offers | Planned | Expiring offers and queue fairness |
| F01 | Floor plan editor and service dashboard | Planned | Drag/resize tables; accessible alternative; live states |
| F02 | Seating optimisation, table combinations, sections, blocks | Planned | Deterministic constraint solver; manual override |
| F03 | Shift preparation, pacing and cover forecasting | Planned | Real-time snapshots and clear forecast uncertainty |
| C01 | Guest profiles and venue-shared history | Prototype | Scoped guest names; richer CRM fields remain planned |
| C02 | Tags, VIPs, preferences, dietary data, notes, perks | Planned | Permissioned notes, consent and retention controls |
| C03 | Deduplication, import/export, visits and POS spend | Planned | Reviewable merges and reversible imports |
| M01 | Email/SMS campaigns, templates, segmentation, automation | Planned | Opt-out enforcement, dry run, idempotency, delivery metrics |
| M02 | Private booking links, loyalty/perks, attribution | Planned | Revocable links, campaign reporting |
| P01 | Deposits, add-ons, prepayments, refunds, no-show fees | External | Hosted payment flow; signed idempotent webhooks; no PAN storage |
| E01 | Events, experiences, private rooms, menus and minimums | Planned | Capacity, release rules, deposits and booking lifecycle |
| A01 | Venue/group reports, occupancy, revenue, retention | Planned | Reconcile source events; CSV export, filtering |
| I01 | Public API, scoped keys, webhooks | Planned | Versioned OpenAPI, signature checks, retries |
| I02 | POS/PMS, Google, social and booking channels | External | Adapter contracts; approved provider credentials/sandbox |
| V01 | Voice receptionist | Planned | Opt-in telephony, booking tool, handoff, privacy safeguards |
| V02 | AI recommendations and forecast | Planned | Evaluation against deterministic baseline; no autonomous charges |
| G01 | Multi-tenant/group and venue domain | Prototype | Tenant-scoped relations; no authenticated access layer yet |
| G02 | Staff RBAC, audit, GDPR exports/erasure, retention | Planned | Negative authorization tests and configurable lifecycle |
| G03 | Reputation and feedback | Planned | Feedback requests, review ingestion through approved APIs |
| G04 | Tablet/mobile PWA, real-time sync, offline recovery | Planned | Conflict-aware reconnect and keyboard accessibility |

## Official reference pages
- https://sevenrooms.com/platform/reservations-waitlist/
- https://sevenrooms.com/platform/table-management/
- https://sevenrooms.com/platform/crm/
- https://sevenrooms.com/platform/marketing-automation/
- https://sevenrooms.com/platform/reporting/
- https://sevenrooms.com/platform/event-management/
- https://sevenrooms.com/platform/integrations-apis/
- https://sevenrooms.com/pricing/
- https://sevenrooms.com/restaurant-groups/
- https://sevenrooms.com/hub/guest-experience/

Track verified behavior and implementation status separately. Never assume access to a partner API or use another product's branding.
