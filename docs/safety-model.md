# CloudPurge safety model

CloudPurge deletes real resources, so every path to a deletion passes several independent checks.
Anything uncertain ends in "keep".

## Rules the live executor always follows

1. **Report mode is the default.** In `Report` mode nothing is tagged or deleted.
2. **Only clear evidence counts.** Each resource type has its own narrow rule. Types without a rule are never touched.
3. **No approval, no deletion.** With `require_approval = true` (the default) a resource needs
   `cloudpurge-decision=approve` and a non-empty `cloudpurge-approver`.
4. **Grace period.** Deletion happens only after `grace_days` have passed since the runbook first saw the approval.
5. **Evidence re-check.** The resource must still match its unused rule in the same run that deletes it.
6. **Changed evidence cancels approval.** If a tagged resource is in use again, all CloudPurge tags, including the
   approval, are removed. It must be found and approved again.
7. **Protection wins.** `cloudpurge-exclude` or `cloudpurge-protect` set to `true`, `yes` or `1` on the resource or
   its resource group means it is never touched, even if approved.
8. **Rejection is permanent.** `cloudpurge-decision=reject` keeps the resource for good.
9. **Locks are respected.** CloudPurge never removes locks; a locked resource fails to delete and the failure is logged.
10. **System resource groups are skipped**, for example `NetworkWatcherRG`, `DefaultResourceGroup-*`, `MC_*`.
11. **Every outcome is audited**, including skips and failures, in the job output and a JSON file per run.

## States

| Outcome | Meaning |
|---|---|
| `PROTECTED` | Protection tag on the resource or its resource group |
| `NEW CANDIDATE` | Found unused for the first time; tagged `pending-review` |
| `PENDING REVIEW` | Waiting for a reviewer |
| `REJECTED` | Reviewer chose to keep it |
| `APPROVAL INVALID` | `approve` set without an approver name; treated as not approved |
| `APPROVED ... grace started` | Approval seen; grace period begins |
| `GRACE` | Grace period still running |
| `WOULD DELETE` | Report mode: would be deleted in Enforce mode |
| `DELETED` | Deleted after approval, grace and re-check |
| `DELETE FAILED` | Azure refused (lock, dependency, permission); nothing forced |
| `IN USE AGAIN` | Evidence changed; tags and approval removed |

## Automatic mode

With `require_approval = false`, steps 3 and 8 do not apply: a resource is deleted `grace_days` after it was first
detected, if it is still unused. All other rules still apply. Use it for sandbox or lab subscriptions; keep approval
on for anything shared or production.

## Known limitations

- `cloudpurge-approver` is a name typed into a tag, not a verified identity. Anyone who can write tags on a resource
  can approve it. The Azure Activity Log does record which identity changed the tag; restrict tag-write rights with
  RBAC where this matters.
- The managed identity has Contributor on the subscription. Scope it to specific resource groups if you only want
  CloudPurge to clean part of a subscription.
- "Unused" means "matches a rule", not "has no business value". A detached disk can still be a needed backup, which is
  why approval is on by default.

## Offline simulator

The Python simulator in `src/cloudpurge` works only on synthetic data. It has no Azure SDK, no credentials and no
delete command. Its approvals are a demonstration of the same state machine and cannot affect Azure.
