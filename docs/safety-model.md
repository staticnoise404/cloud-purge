# CloudPurge safety model

## Non-negotiable portfolio boundaries

1. The project uses synthetic inventory data only.
2. The application does not connect to Azure or any cloud subscription.
3. There is no Azure SDK, credential flow, live scanner, or deployment.
4. There is no delete command or deletion executor.
5. A recorded approval is a local workflow demonstration and cannot authorize a real action.
6. Missing evidence, unsupported resource types, or ambiguous relationships result in `NOT_EVALUATED`.
7. Changed inventory evidence invalidates a prior decision.
8. Every discovery and review decision is recorded in the local application event history.

## Candidate and decision states

| State | Meaning |
|---|---|
| PENDING_REVIEW | A synthetic candidate signal needs human review |
| PROTECTED | A sample protection tag is present |
| IN_USE | The sample resource signal indicates an association/state |
| NOT_EVALUATED | No safe sample rule or insufficient evidence |
| APPROVED_PENDING_GRACE | A reviewer approved the simulated candidate; grace period is running |
| APPROVED_READY_FOR_REVALIDATION | Grace period passed; this is still only a demo state |
| APPROVAL_EXPIRED | Demo approval validity window ended |
| REJECTED | Reviewer rejected the simulated candidate |
| CANCELLED | Reviewer cancelled the demo approval during grace period |

## Important limitations

The CLI accepts an operator-supplied approver name and ticket reference. It does not authenticate a real identity. SQLite event history is append-only through normal application operations, but a local database owner can modify it. These limitations are documented because this is a portfolio simulation, not a production cleanup service.

## Sample protection tags

- `cloudpurge-exclude=true`
- `cloudpurge-protect=true`

Values `true`, `yes`, and `1` are treated as enabled. These tags are sample policy inputs only; they are not read from Azure.
