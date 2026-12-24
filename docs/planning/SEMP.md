# Software Engineering Management Plan
Version 0.1 candidate | 2026-12-22 | owner directive, issue #7.
## Objective and scope
Independent self-hostable hospitality suite with feature parity goals in docs/parity.md; original code, free core, provider costs/permissions external. Stakeholders: owners, hosts, guests, venue operators, support/ops, data subjects. No external deployment or real customer data at pre-alpha. Publicly described behavior is a goal, not proof of proprietary parity.
## Method and authority
Iterative stage-gated engineering. Owner sets scope and approves consequential decisions, releases, costs, licenses and irreversible actions. Architect maintains decisions and interfaces; implementer develops; QA verifies; independent reviewer accepts; security/operations roles review relevant risks. See GOVERNANCE.md. A single agent may fill several roles except independent acceptance of its own work.
## Lifecycle
| Phase | Entry/dependencies | Deliverables and exit evidence |
|---|---|---|
| P0 Foundation | owner intent, repository assessment | SEMP, registry, RTM, architecture, ADR, risk, threat model, baseline CI and independent acceptance |
| P1 Infrastructure | accepted P0 | authenticated identity, database migrations, authorization, API contract; integration/negative tests, migration rollback |
| P2 Functional | accepted P1 | bounded reservation, CRM, waitlist, floor and booking UI increments; requirements tests and security review |
| P3 MVP | accepted P2 essentials | synthetic end-to-end workflow, accessibility checks, agreed MVP acceptance |
| P4 Reliability | accepted MVP, representative workload | latency/load profiles, resource budgets, fault/recovery exercises, measured SLOs |
| P5 Release | accepted P4 | privacy/legal review, threat/ASVS assessment, SBOM, provenance, rollback, operations acceptance, owner release approval |
| P6 Operations | approved release | metrics, incident response, patches, recovery drills and feedback; recurring review |
No phase exit merely on implementation; record evidence and approval. Product milestones M0–M6 map to these gates in ROADMAP.md.
## Requirements/configuration/architecture
Machine-readable registry and RTM, stable IDs, approval for changes. Modular monolith and explicit adapters; database isolation and least privilege; ADR for consequential choices; no speculative microservices. Git workflow and review in GOVERNANCE.md. Versioned interfaces and backwards compatibility policy prior to stable release.
## V&V and security
Risk-based strategy in docs/evaluation/strategy.md, threat model and risk register. Each change maps tests and exact-commit evidence. Security/privacy by design; no real PII in tests, approved provider sandbox only. Assess dependency licenses, vulnerability/provenance, least privilege and secrets before introducing libraries. Escalate unresolved high risk before any release.
## Metrics and QA
Per increment measure requirements with acceptance/test links, executed/pass/fail/blocked tests, open high risks, review state, CI commit match, coverage when tooling established, regression count and defect age. For performance record latency percentiles, throughput, CPU/RAM/database growth and test workload, no capacity claim without evidence. Set and review targets before P4; initial targets in registry are proposals pending measurement. No metric is a substitute for review.
## Release and maintenance
SemVer 2.0.0, initial 0.x unstable API, changelog, immutable candidate commit, reproducible dependency lock/build, signed or attested artifacts where feasible, SBOM, migration/rollback and restoration evidence. No external release until owner approval. Patch priority by severity; keep incident and vulnerability records private when sensitive. Define SLOs, incident owner, runbooks, backup drills and telemetry redaction before P5. Reassess standards, debt and risks each checkpoint.