# CloudPurge safety model

## Non-negotiable rules

1. No human approval, no deletion.
2. Approval identifies the exact Azure resource ID and the fingerprint of the evidence reviewed.
3. Every decision includes an operator name and change/ticket reference.
4. Approval expires; an expired decision cannot be reused.
5. A grace period must pass after approval. Cancellation is allowed during that period.
6. An inventory evidence change invalidates the prior decision.
7. A fresh pre-action check must confirm the same resource still exists and still meets its resource-specific policy.
8. Any dependency, lock, deny assignment, protected tag, unsupported type, missing evidence, or failed check means stop.
9. Discovery and execution identities are separate. Discovery must not have delete permissions.
10. Every discovery, decision, cancellation, and future action must be auditable.
11. This release has no Azure delete operation.

## Candidate and decision states

| State | Meaning |
|---|---|
| PENDING_REVIEW | A supported candidate signal needs human review |
| PROTECTED | A CloudPurge protection tag is present |
| IN_USE | The resource-specific signal indicates an association/state |
| NOT_EVALUATED | No safe resource-specific rule or insufficient evidence |
| APPROVED_PENDING_GRACE | Human approved; grace period is still running |
| APPROVED_READY_FOR_REVALIDATION | Grace period passed and approval has not expired; this is still not delete authorization |
| APPROVAL_EXPIRED | Approval validity window ended |
| REJECTED | Human rejected the candidate |
| CANCELLED | Human cancelled an approval during the grace period |

The stored state is not itself proof that a future deletion is allowed. The production executor must repeat all checks and require a fresh, authenticated approval for the current resource snapshot.

## Evidence invalidation

Candidate fingerprints cover the resource ID, name, type, location, resource group, subscription, tags, properties, assessment, signal, and reason. A changed fingerprint resets the current decision and appends an EVIDENCE_CHANGED_REVIEW_RESET event. This prevents an approval for one inventory snapshot from silently carrying over to a materially different resource state.

## Current CLI limitation

The current CLI asks the operator to supply --approver and --ticket. This is useful for a local workflow and tests, but the supplied name is not authenticated identity. A production approval portal must authenticate the user with Microsoft Entra ID and authorize who can approve which resources.

## Tags

- cloudpurge-exclude=true: exclude from candidate review.
- cloudpurge-protect=true: exclude from candidate review.

The tag key and truthy value check is case-insensitive. Supported truthy values are true, yes, and 1. Protection tags are supplementary only. Later stages must also query Azure resource locks, deny assignments, Azure Policy, service relationships, and resource-specific dependencies.

## Current storage limitation

SQLite is a local development store. Its event history is append-only through the CloudPurge application code, but a local database owner can modify it. Production audit events must be stored in a durable, access-controlled service with retention and tamper-evidence.
