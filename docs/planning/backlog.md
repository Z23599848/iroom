# Engineering Kanban (checkpoint snapshot)
Authoritative task details in GitHub issues; reconcile at handoff.
| Work | Priority | State | Dependency | Acceptance |
|---|---|---|---|---|
| PR #1 | P0 | Verified (CI only) | none | independent review, license confirmation, authorized merge |
| #7 governance | P0 | Verified (CI only) | #1 | validator/tests, exact CI, independent review and merge |
| #9 database feasibility experiment | P0 | Verified (lab CI only) | PR #8 candidate | Real isolated PostgreSQL lab; independent review before merge |
| #11 staff authorization feasibility experiment | P0 | Verified (lab CI only) | PR #10 candidate | Role matrix and local guarded facade; independent acceptance pending |
| #13 persistent membership experiment | P0 | Review | PR #12 candidate | Real DB membership checks, atomic scoped cancellation/audit; independent acceptance pending |
| #2 identity/data/API | P1 | Blocked | accepted P0 | SEC-001/DATA-001/G01/I01 |
| #3 core workflow | P2 | Backlog | #2 | reservation/floor/waitlist acceptance |
| #4 CRM | P2 | Backlog | #2 | CRM/privacy/feedback acceptance |
| #5 commercial ops | P2 | Backlog | #2 | provider sandbox, reporting, campaigns |
| #6 integrations/AI/release | P4/P5 | Backlog | core MVP | performance/security/recovery and release gates |
Next bounded work after P0 acceptance: #2 design and validate PostgreSQL migration + tenant isolation integration tests, before public HTTP endpoints.