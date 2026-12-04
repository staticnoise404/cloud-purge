# CloudPurge architecture

## Portfolio simulation architecture

CloudPurge runs locally and uses synthetic resource records committed under `data/`. No Azure API, credential, subscription, or cloud infrastructure is involved.

```text
Synthetic JSON inventory
        |
        v
ResourceRecord normalization
        |
        v
Conservative policy engine
   /      |        \
PROTECTED IN_USE  NOT_EVALUATED
        |
   NEEDS_REVIEW
        |
        v
Local SQLite candidate register
        |
  Human approve / reject
        |
 Grace period + expiry
        |
 Evidence fingerprint check
        |
        v
Local audit event history
```

## Modules

- `models.py` normalizes Azure-style sample objects into immutable domain records.
- `policy.py` applies narrow, resource-specific rules. Missing evidence is unknown, not proof of non-use.
- `approvals.py` stores review decisions and application-level audit events. Changed evidence invalidates a prior decision.
- `cli.py` exposes local demo, candidate review, decision, cancellation, and audit commands.

## Deliberate exclusions

- No Azure SDK, Azure CLI invocation, or network client.
- No credentials, subscription discovery, or live inventory.
- No Azure resource deployment or hosting.
- No delete API, deletion executor, or deletion permission.

The sample resource IDs and metadata are fictional test fixtures. The approval workflow demonstrates control design only; it is not production authorization.
