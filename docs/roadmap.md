# Delivery roadmap
- M0 foundation: clean-room inventory, domain prototype, tests, license.
- M1 operational MVP: PostgreSQL migrations and authenticated API; RBAC and tenant isolation; floor-plan editor; services, availability and atomic reservation lifecycle; waitlist; tablet host UI and public widget.
- M2 guest intelligence: CRM, tags, visits, import/export, consent, retention and feedback.
- M3 commercial operations: experiences, deposits/refunds, payment provider sandbox, messaging campaigns, transactional outbox and analytics.
- M4 ecosystem: POS/PMS, approved booking channel integrations, API keys and webhook SDK, group dashboards.
- M5 intelligence: constraint-based seating solver, ETA/forecast evaluation, optional local voice/LLM adapter with human handoff.
- M6 release: production threat model, load and accessibility tests, backups/restoration, container packaging, migration guides and demo environment.

## Definition of done
Each feature has acceptance criteria tied to parity IDs, implementation, unit/integration tests, negative authorization tests where applicable, documentation, and green CI. No feature counts as complete merely because its UI exists. No live customer data or real payments in automated tests.
