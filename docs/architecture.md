# CloudPurge architecture

CloudPurge has two parts that implement the same workflow:

| Part | Where it runs | Purpose |
|---|---|---|
| Live executor (`azure/`) | Azure Automation, against a real subscription | Finds, tags, and after approval deletes unused resources |
| Offline simulator (`src/cloudpurge`) | Locally and in CI, on synthetic JSON | Designs and tests the rules and the approval state machine |

## Live executor

```text
 Azure DevOps pipeline ──terraform apply──▶ rg-cloudpurge
                                             ├─ Automation Account (system-assigned managed identity)
                                             │    ├─ Runbook: Invoke-CloudPurge (PowerShell 7.2)
                                             │    └─ Schedule: daily 02:00 IST
                                             └─ Storage account: cloudpurge-audit container

 Managed identity ── Contributor ─────────────▶ Subscription  (read, tag, delete)
                  └─ Storage Blob Data Contributor ▶ audit storage (write run logs)
```

### Run flow

```text
Connect-AzAccount -Identity
        │
        ▼
Discover unused resources (per-type rules)
        │
        ├── protected tag on resource or RG ───────────────▶ PROTECTED, skipped
        ├── cloudpurge-decision=reject ────────────────────▶ REJECTED, kept
        ├── not tagged yet ────────────────────────────────▶ tag pending-review + detected date
        ├── pending, no approval ──────────────────────────▶ PENDING REVIEW
        ├── approved, grace not started ───────────────────▶ tag approved-grace + approved-on
        ├── approved, grace running ───────────────────────▶ GRACE (n days left)
        └── approved, grace over, still unused this run ───▶ DELETE
                                                              │
Previously tagged but now in use ──▶ clear all CloudPurge tags (approval cancelled)
                                                              │
                                                              ▼
                                       Job output + JSON audit file per run
```

### Tags

| Tag | Written by | Meaning |
|---|---|---|
| `cloudpurge-status` | Runbook | `pending-review`, `approved-grace` or `rejected` |
| `cloudpurge-detected` | Runbook | Date the resource was first found unused |
| `cloudpurge-approved-on` | Runbook | Date the runbook first saw the approval; grace period starts here |
| `cloudpurge-decision` | Reviewer | `approve` or `reject` |
| `cloudpurge-approver` | Reviewer | Name of the person approving; required for approval |
| `cloudpurge-ticket` | Reviewer | Optional change or ticket reference, copied to the audit log |
| `cloudpurge-exclude` / `cloudpurge-protect` | Anyone | `true`/`yes`/`1` = never touch (resource or resource group) |

Keeping state in tags means there is no extra database to run, a reviewer can work from the portal or the
Azure CLI, and the Azure Activity Log records who changed each tag.

## Offline simulator

```text
Synthetic JSON inventory
        │
        ▼
ResourceRecord normalization
        │
        ▼
Conservative policy engine ── PROTECTED / IN_USE / NOT_EVALUATED
        │
   NEEDS_REVIEW
        │
        ▼
Local SQLite candidate register ── human approve / reject
        │
 Grace period + expiry ── evidence fingerprint check
        │
        ▼
Local audit event history
```

- `models.py` normalizes Azure-style sample objects into immutable records.
- `policy.py` applies narrow, resource-specific rules. Missing evidence is unknown, not proof of non-use.
- `approvals.py` stores review decisions and audit events. Changed evidence invalidates a prior decision.
- `cli.py` exposes demo, candidate review, decision, cancellation and audit commands.

The simulator has no Azure SDK, credentials or delete command. It is safe to run anywhere.
