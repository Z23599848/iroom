# Technical debt
| ID | Finding | Priority | Work |
|---|---|---|---|
| TD-001 | public Store.db bypasses domain constraints; caller tenant IDs | critical before exposure | #2 |
| TD-002 | SQLite serialized writers, no migrations/restore evidence | high | #2/#6 |
| TD-003 | no explicit name/length validation or bounded HTTP inputs | high before API | #2 |
| TD-004 | mutable action tags, no dependency/license/secret scanners or SBOM | high before release | #7/#6 |
| TD-005 | no coverage measurement, stress tests, property/fuzz or accessibility tests | high | #3/#6 |
| TD-006 | branch unprotected; detailed settings permission denied | high | #7 owner action |
| TD-007 | provider feature inventory is public descriptions not acceptance evidence | medium | #3–6 |
No debt item is accepted as production risk without explicit review.