# CloudPurge architecture

## Implemented in v0.2.0

```text
Azure Subscription
       |
       v
Azure Resource Graph (read-only)
       |
       v
Paged resource inventory (max 1,000 rows per request)
       |
       v
ResourceRecord normalization
       |
       v
Conservative resource-specific policy
       |
       +----> PROTECTED
       +----> IN_USE
       +----> NOT_EVALUATED
       |
       +----> NEEDS_REVIEW
                    |
                    v
            SQLite candidate register
                    |
             Human approve / reject
                    |
            Grace period + expiry
                    |
          Evidence fingerprint check
                    |
                    v
            Audit event history

No deletion executor is present.
```

## Modules

- `models.py` normalizes Resource Graph objects into immutable domain records.
- `inventory.py` queries Resource Graph and follows continuation tokens. A truncated response without a token is an error; incomplete inventory is never silently accepted.
- `policy.py` applies narrowly scoped rules. A missing property is treated as unknown, not as evidence of non-use.
- `approvals.py` stores current candidate state and appends discovery/decision events to SQLite. A changed evidence fingerprint invalidates an earlier decision.
- `cli.py` exposes demo, scan, candidate review, decision, cancellation, and audit commands.

## Planned production architecture

- **Discovery identity:** read-only permissions scoped to the target subscription(s). It must not have delete permissions.
- **Analysis service:** resource-specific usage windows, metrics, dependency relationships, ownership, tags, policy state, and lock checks.
- **Approval service:** Entra ID-authenticated approver, resource ID, evidence fingerprint, ticket/change reference, decision timestamp, expiry, and grace period.
- **Revalidation service:** fetch the exact resource again before any future operation; compare ID, type, tags, dependencies, locks, and resource-specific evidence. A changed resource returns to review.
- **Execution identity:** separate managed identity with only the narrowly scoped permissions needed by explicitly supported resource types.
- **Audit storage:** durable, access-controlled event store with defined retention and tamper-evidence. The local SQLite event table is for development and is not tamper-proof.
- **Orchestration:** Azure Functions for scheduled inventory and workflow triggers.
- **Delivery:** Azure DevOps pipeline with test, plan, approval, and separately protected deployment stages.

Resource groups, shared networking, security controls, and other high-impact resources require a separate risk class and policy. They must not inherit a generic orphan-resource rule.
