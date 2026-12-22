# Architecture context and failure boundaries
Current: local synthetic caller -> Python Store -> SQLite file/memory; no network listener. Caller is trusted for the local experiment only. Proposed: guest browser/staff tablet -> TLS reverse proxy -> API identity + authorization -> domain modules -> PostgreSQL (tenant composite FKs/RLS); outbox -> bounded worker -> provider adapters. Each arrow crosses an interface; browser, external providers and tenant boundary are untrusted. Staff roles: owner, manager, host, read-only; detailed permission matrix pending #2. API must derive tenant from validated session, not client-supplied IDs. Guest self-service uses expiring scoped tokens. Integration credentials per tenant, webhook signature/anti-replay/idempotency, no PAN/CVV. Logs/metrics redact guest PII.
```mermaid
flowchart TD
  Guest[Guest browser] --> Proxy[TLS proxy]
  Staff[Staff tablet] --> Proxy
  Proxy --> API[API and identity]
  API --> Domain[Domain modules]
  Domain --> DB[(PostgreSQL)]
  DB --> Worker[Outbox worker]
  Worker --> Provider[Approved provider]
  Provider --> API
```
Failure modes: DB unavailable -> fail closed and return bounded error; retries -> idempotency; provider outage -> outbox backoff and manual handoff; stale tablet -> reconcile with server; exhausted capacity -> conflict not overbook; failed migration -> stop and restore verified backup. These are proposed controls, not implemented.
See docs/architecture.md for baseline, decisions/ADR-001.md and ADR-002.md for rationale, specifications/interfaces/domain.md for prototype contract. Deployment, interfaces and data flows will be elaborated before P1 exit.
## Staff authorization feasibility
ADR-003 / EXP-0002 proposes a server-side policy with authoritative tenant membership and assigned venues; local reservation facade illustrates read/create/cancel checks. It is not a production adapter, session system or network interface.
## Persistent membership feasibility
EXP-0003 and ADR-004 evaluate restricted PostgreSQL procedures in a separate schema. Authentication adapter and RLS integration remain undecided production work; no public interface.