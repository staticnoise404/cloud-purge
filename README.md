# CloudPurge

<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=20&pause=900&color=58A6FF&center=true&vCenter=true&width=760&lines=Discover+unused+Azure+resources;Require+human+approval;Hold+a+grace+period;Re-check%2C+delete%2C+audit" alt="CloudPurge workflow: discover, approve, grace period, re-check, delete, audit" />
</p>

<p align="center">
  <strong>Approval-based cleanup of unused Azure resources</strong><br/>
  <em>Discover. Approve. Wait. Re-check. Delete. Audit.</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Azure_Automation-0078D4?style=flat-square&logo=microsoftazure&logoColor=white"/>
  <img src="https://img.shields.io/badge/PowerShell_7.2-5391FE?style=flat-square&logo=powershell&logoColor=white"/>
  <img src="https://img.shields.io/badge/Terraform-7B42BC?style=flat-square&logo=terraform&logoColor=white"/>
  <img src="https://img.shields.io/badge/Azure_DevOps-0078D7?style=flat-square&logo=azuredevops&logoColor=white"/>
  <img src="https://img.shields.io/badge/Python_simulator-3776AB?style=flat-square&logo=python&logoColor=white"/>
</p>

Orphaned disks, unattached public IPs and leftover NICs keep billing long after the VM they belonged to is gone.
CloudPurge finds them in a live Azure subscription and removes them, but **never on its own say-so**:
every deletion needs a human approval, waits out a grace period, and is re-checked right before it happens.
Every outcome is written to an audit log.

It runs entirely on Azure-native services: an **Azure Automation** runbook on a daily schedule, signed in with a
**managed identity** (no secrets), deployed with **Terraform** through an **Azure DevOps YAML pipeline**.

## Architecture

<p align="center">
  <img src="assets/cloudpurge-workflow.svg" alt="CloudPurge animated workflow: live discovery with managed identity, rule checks, tagging, human approval, grace period, evidence re-check, deletion and audit log" width="100%"/>
</p>

## What this project demonstrates

| Area | In this repo |
|---|---|
| Azure automation | Scheduled Azure Automation runbook (PowerShell 7.2, Az modules) |
| Identity & security | System-assigned managed identity, least-secret design, RBAC role assignments |
| Infrastructure as code | Terraform (azurerm 4.x) with input validation, outputs and a remote-state backend |
| CI/CD | Azure DevOps multi-stage YAML: test → validate → Checkov → plan → approval-gated apply |
| Governance | Tag-driven approval workflow, protection tags, resource locks respected, audit trail |
| Cost optimization | Removes orphaned disks, public IPs, NICs, old snapshots and empty resource groups |
| Testing | Python simulator of the same workflow with 30 unit tests and Ruff linting |

## How it works

<p align="center">
  <img src="assets/cloudpurge-steps.svg" alt="Animated: CloudPurge in 6 steps — find, mark, a person approves, wait 3 days, check again, delete and log" width="100%"/>
</p>

1. **Discover** – once a day the runbook scans the subscription with the Automation Account's managed identity.
2. **Assess** – narrow, per-type rules decide what is unused. Only clear evidence counts.
3. **Tag** – each unused resource is tagged `cloudpurge-status=pending-review` and `cloudpurge-detected=<date>`.
4. **Approve** – a person reviews it and adds `cloudpurge-decision=approve` plus `cloudpurge-approver=<name>`
   (and optionally `cloudpurge-ticket=<change ref>`), or `cloudpurge-decision=reject` to keep it.
5. **Grace period** – the approval starts a grace period (default 3 days), shown as `cloudpurge-status=approved-grace`.
6. **Re-check** – after the grace period the resource must still be unused in that run. If it was used again at
   any point, all CloudPurge tags, including the approval, are removed and it needs a new review.
7. **Delete and audit** – the resource is deleted and the run's outcome for every resource is written as JSON to a
   storage account, as well as to the Automation job output.

**No approval = no deletion.**

<p align="center">
  <img src="assets/cloudpurge-terminal.svg" alt="Animated terminal: example CloudPurge run showing new, pending, approved, grace, deleted and protected resources and the audit log" width="100%"/>
</p>

### Example audit record

Every run writes one JSON file with a record like this for each resource it looked at:

```json
{
  "timestamp": "2026-12-05T20:30:01.0000000Z",
  "runId": "20261205-203001",
  "mode": "Enforce",
  "type": "Disk",
  "name": "disk-test-07",
  "resourceGroup": "rg-lab",
  "evidence": "diskState=Unattached, no managedBy",
  "approver": "Rishi",
  "ticket": "CHG-1042",
  "outcome": "DELETED"
}
```

### Approve or reject from the Azure CLI

```bash
# approve
az tag update --operation merge --resource-id "<resource-id>" \
  --tags cloudpurge-decision=approve cloudpurge-approver="Rishi" cloudpurge-ticket="CHG-1042"

# reject (CloudPurge keeps it and never asks again)
az tag update --operation merge --resource-id "<resource-id>" --tags cloudpurge-decision=reject

# see everything waiting for review
az resource list --tag cloudpurge-status=pending-review -o table
```

## What it cleans

| Type | Counts as unused when | Default |
|---|---|---|
| `Disk` | Disk state is `Unattached` and nothing manages it | On |
| `PublicIp` | No IP configuration and no NAT gateway | On |
| `Nic` | Not attached to a VM or a private endpoint | On |
| `Nsg` | Not linked to any subnet or NIC | Opt-in |
| `Snapshot` | Older than `snapshot_retention_days` (30) | Opt-in |
| `EmptyResourceGroup` | Contains no resources (system groups such as `NetworkWatcherRG` are always skipped) | Opt-in |

## Safety model

| Guardrail | How |
|---|---|
| Dry run first | `mode = "Report"` (the default) lists what would happen and changes nothing |
| Human approval | Deletion needs `cloudpurge-decision=approve` **and** a named `cloudpurge-approver` |
| Grace period | Deletion only after `grace_days` have passed since the approval |
| Evidence re-check | The resource must still match an unused rule in the run that deletes it |
| Approval reset | If a resource is used again, its approval is removed automatically |
| Protection tags | `cloudpurge-exclude` or `cloudpurge-protect` = `true`/`yes`/`1` on a resource **or its resource group** |
| Resource locks | Respected; a locked resource fails to delete and the failure is logged |
| Least secrets | Managed identity only, no keys or passwords in code or pipeline |
| Self-protection | CloudPurge's own resources carry `cloudpurge-protect=true` |
| Audit trail | One JSON file per run in a versioned storage container with soft delete |

Fully automatic cleanup is available by setting `require_approval = false`: resources are then deleted
`grace_days` after they were first detected, if they are still unused. See [docs/safety-model.md](docs/safety-model.md).

## Repository layout

```
.
├── azure/
│   ├── runbooks/Invoke-CloudPurge.ps1   # live executor (Azure Automation, PowerShell 7.2)
│   └── terraform/                       # automation account, identity, RBAC, audit storage, schedule
├── src/cloudpurge/                      # offline Python simulator of the same workflow
├── tests/                               # simulator unit tests
├── data/sample_inventory.json           # synthetic inventory for the simulator
├── docs/                                # architecture, safety model, development guide
└── azure-pipelines.yml                  # test → validate → plan → approval → apply
```

## Deploy to Azure

### From your machine

```bash
az login
cd azure/terraform
cp terraform.tfvars.example terraform.tfvars   # set subscription_id and a unique audit_storage_account_name
terraform init
terraform plan
terraform apply
```

You need **Owner** (or **User Access Administrator**) on the subscription, because Terraform creates the
identity's role assignments.

### With the Azure DevOps pipeline

1. Create an Azure Resource Manager service connection named `cloudpurge-sc`.
2. Create a variable group `cloudpurge` with `SUBSCRIPTION_ID`, `TF_STATE_RG`, `TF_STATE_SA` and `AUDIT_SA`.
3. Uncomment the `backend "azurerm"` block in `azure/terraform/provider.tf`.
4. Create an environment `cloudpurge-prod` and add an approval check to it.
5. Run the pipeline with **Plan** and **Apply** ticked.

Every push and pull request runs the tests, runbook lint, `terraform validate` and Checkov without touching Azure.

## Try it safely

1. Create a disk that is attached to nothing:
   ```bash
   az group create -n rg-cloudpurge-test -l centralindia
   az disk create -g rg-cloudpurge-test -n orphan-disk-01 --size-gb 4 --sku Standard_LRS
   ```
2. **Automation Account → Runbooks → Invoke-CloudPurge → Start** with `MODE = Report`. The job output shows:
   ```
   Disk   orphan-disk-01   RG=rg-cloudpurge-test   NEW CANDIDATE
   ```
3. Run it with `MODE = Enforce`: the disk is tagged `pending-review`.
4. Approve it with the `az tag update` command above and run again: the grace period starts.
5. Run with `GRACEDAYS = 0` to see the re-check and the deletion, then open the audit container.

When the Report output looks right for your subscription, set `mode = "Enforce"` and apply again.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `mode` | `Report` | `Report` (dry run) or `Enforce` |
| `require_approval` | `true` | `false` = delete automatically after the grace period |
| `grace_days` | `3` | Days between approval and deletion |
| `resource_types` | `["Disk","PublicIp","Nic"]` | Add `Nsg`, `Snapshot`, `EmptyResourceGroup` to widen |
| `snapshot_retention_days` | `30` | Age at which snapshots count as unused |
| `schedule_time` | `02:00` | Daily run time (IST) |
| `audit_retention_days` | `365` | How long audit files are kept |

## Offline simulator

`src/cloudpurge` is a Python model of the same workflow that runs on synthetic data with no Azure access.
It is used to design and test the rules, and runs in CI on every commit.

```bash
python -m pip install -e ".[dev]"
python -m pytest
python -m cloudpurge demo --input data/sample_inventory.json --output data/demo-report.json
python -m cloudpurge candidates
python -m cloudpurge decide --resource-id "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/lab-rg/providers/Microsoft.Compute/disks/orphan-disk-01" --decision approve --approver "Demo Reviewer" --ticket "DEMO-1001"
python -m cloudpurge audit
```

## Author

**Rishi Raj Yadav**
Azure Cloud & DevOps Engineer
[GitHub @staticnoise404](https://github.com/staticnoise404)
