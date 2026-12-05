<#
.SYNOPSIS
    CloudPurge live executor: finds unused Azure resources, waits for human approval,
    holds a grace period, re-checks the evidence and only then deletes.

.DESCRIPTION
    Runs as an Azure Automation runbook (PowerShell 7.2) and signs in with the
    Automation Account's system-assigned managed identity. No secrets are stored.

    The workflow is driven entirely by Azure resource tags, so a reviewer can approve
    or reject from the portal or the Azure CLI:

      DISCOVER   Unused resource found        -> tag  cloudpurge-status   = pending-review
                                                   tag  cloudpurge-detected = <date>
      REVIEW     Human adds                   ->      cloudpurge-decision = approve | reject
                                                      cloudpurge-approver = <name>
                                                      cloudpurge-ticket   = <change ref>  (optional)
      GRACE      Runbook sees the approval    -> tag  cloudpurge-status   = approved-grace
                                                   tag  cloudpurge-approved-on = <date>
      VERIFY     After GraceDays the resource must STILL be unused this run
      DELETE     Resource is deleted and the outcome written to the audit log

    Safe branches:
      - cloudpurge-exclude / cloudpurge-protect = true|yes|1 on the resource or its
        resource group -> never touched
      - cloudpurge-decision = reject -> kept, never deleted
      - Resource becomes used again at any point -> all CloudPurge tags (including the
        approval) are removed, so a new review is needed
      - Mode = Report -> nothing is tagged or deleted, findings are only reported
      - Resource locks are respected; a locked resource fails to delete and is logged

    Set RequireApproval = false for fully automatic cleanup: resources are then deleted
    GraceDays after they were first detected, as long as they are still unused.

.PARAMETER Mode
    Report (default) = dry run, no changes.  Enforce = tag, and delete approved resources.
#>

param(
    [ValidateSet("Report", "Enforce")]
    [string] $Mode = "Report",

    [string] $RequireApproval = "true",

    [int] $GraceDays = 3,

    [int] $SnapshotRetentionDays = 30,

    # Comma-separated list. Conservative default; add Nsg, Snapshot, EmptyResourceGroup to widen.
    [string] $ResourceTypes = "Disk,PublicIp,Nic",

    [string] $SubscriptionIds = "",

    # Optional: storage account + container for the JSON audit log of every run
    [string] $AuditStorageAccount = "",
    [string] $AuditContainer = "cloudpurge-audit"
)

$ErrorActionPreference = "Stop"

$ProtectTags   = @("cloudpurge-exclude", "cloudpurge-protect")
$Truthy        = @("true", "yes", "1")
$TagStatus     = "cloudpurge-status"
$TagDetected   = "cloudpurge-detected"
$TagApprovedOn = "cloudpurge-approved-on"
$TagDecision   = "cloudpurge-decision"
$TagApprover   = "cloudpurge-approver"
$TagTicket     = "cloudpurge-ticket"
$AllCpTags     = @($TagStatus, $TagDetected, $TagApprovedOn, $TagDecision, $TagApprover, $TagTicket)

$SystemRgPrefixes = @("NetworkWatcherRG", "DefaultResourceGroup-", "cloud-shell-storage", "MC_", "AzureBackupRG")

$Now          = (Get-Date).ToUniversalTime()
$Today        = $Now.Date
$RunId        = $Now.ToString("yyyyMMdd-HHmmss")
$NeedApproval = $RequireApproval -in $Truthy
$Types        = $ResourceTypes.Split(",") | ForEach-Object { $_.Trim() } | Where-Object { $_ }

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

function Write-Log {
    param([string] $Message, [string] $Level = "INFO")
    Write-Output ("[{0}] [{1}] {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Level, $Message)
}

# Azure tag names are case-insensitive; PowerShell hashtables are too.
function ConvertTo-TagTable {
    param($Tags)
    $table = @{}
    if ($Tags) { foreach ($key in $Tags.Keys) { $table[$key] = [string]$Tags[$key] } }
    return $table
}

function Test-Protected {
    param([hashtable] $Tags)
    foreach ($name in $ProtectTags) {
        if ($Tags.ContainsKey($name) -and ($Tags[$name].ToLower() -in $Truthy)) { return $true }
    }
    return $false
}

function Get-TagDate {
    param([hashtable] $Tags, [string] $Name)
    $parsed = [datetime]::MinValue
    if ($Tags.ContainsKey($Name) -and [datetime]::TryParse($Tags[$Name], [ref]$parsed)) { return $parsed.Date }
    return $null
}

function New-Candidate {
    param([string] $Id, [string] $Name, [string] $Type, [string] $ResourceGroupName, $Tags, [string] $Evidence)
    [pscustomobject]@{
        Id = $Id; Name = $Name; Type = $Type; ResourceGroupName = $ResourceGroupName
        Tags = (ConvertTo-TagTable $Tags); Evidence = $Evidence
    }
}

function Set-CpTags {
    param([string] $Id, [hashtable] $Tags)
    if ($Mode -ne "Enforce") { return }
    Update-AzTag -ResourceId $Id -Tag $Tags -Operation Merge | Out-Null
}

function Clear-CpTags {
    param([string] $Id, [hashtable] $Tags)
    if ($Mode -ne "Enforce") { return }
    $remove = @{}
    foreach ($name in $AllCpTags) { if ($Tags.ContainsKey($name)) { $remove[$name] = $Tags[$name] } }
    if ($remove.Count -gt 0) { Update-AzTag -ResourceId $Id -Tag $remove -Operation Delete | Out-Null }
}

# ---------------------------------------------------------------------------
# Discovery rules - one per resource type. Only clear "unused" evidence counts.
# ---------------------------------------------------------------------------

function Find-Candidates {
    $found = @()

    if ("Disk" -in $Types) {
        $found += Get-AzDisk | Where-Object { $_.DiskState -eq "Unattached" -and -not $_.ManagedBy } | ForEach-Object {
            New-Candidate $_.Id $_.Name "Disk" $_.ResourceGroupName $_.Tags "diskState=Unattached, no managedBy"
        }
    }
    if ("PublicIp" -in $Types) {
        $found += Get-AzPublicIpAddress | Where-Object { -not $_.IpConfiguration -and -not $_.NatGateway } | ForEach-Object {
            New-Candidate $_.Id $_.Name "PublicIp" $_.ResourceGroupName $_.Tag "no ipConfiguration, no NAT gateway"
        }
    }
    if ("Nic" -in $Types) {
        $found += Get-AzNetworkInterface | Where-Object { -not $_.VirtualMachine -and -not $_.PrivateEndpoint } | ForEach-Object {
            New-Candidate $_.Id $_.Name "Nic" $_.ResourceGroupName $_.Tag "no virtualMachine, no privateEndpoint"
        }
    }
    if ("Nsg" -in $Types) {
        $found += Get-AzNetworkSecurityGroup | Where-Object { $_.Subnets.Count -eq 0 -and $_.NetworkInterfaces.Count -eq 0 } | ForEach-Object {
            New-Candidate $_.Id $_.Name "Nsg" $_.ResourceGroupName $_.Tag "no subnets, no NICs"
        }
    }
    if ("Snapshot" -in $Types) {
        $cutoff = $Today.AddDays(-$SnapshotRetentionDays)
        $found += Get-AzSnapshot | Where-Object { $_.TimeCreated -lt $cutoff } | ForEach-Object {
            New-Candidate $_.Id $_.Name "Snapshot" $_.ResourceGroupName $_.Tags "older than $SnapshotRetentionDays days"
        }
    }
    if ("EmptyResourceGroup" -in $Types) {
        foreach ($rg in $script:ResourceGroups) {
            $name = $rg.ResourceGroupName
            if ($SystemRgPrefixes | Where-Object { $name.StartsWith($_, [System.StringComparison]::OrdinalIgnoreCase) }) { continue }
            if (@(Get-AzResource -ResourceGroupName $name).Count -eq 0) {
                $found += New-Candidate $rg.ResourceId $name "EmptyResourceGroup" $name $rg.Tags "contains no resources"
            }
        }
    }
    return $found
}

# ---------------------------------------------------------------------------
# Decide what happens to one candidate. Returns an outcome string.
# ---------------------------------------------------------------------------

function Invoke-Decision {
    param($c)
    $tags   = $c.Tags
    $rgTags = ConvertTo-TagTable $script:RgTags[$c.ResourceGroupName]

    if ((Test-Protected $tags) -or (Test-Protected $rgTags)) { return "PROTECTED" }

    $decision = if ($tags.ContainsKey($TagDecision)) { $tags[$TagDecision].ToLower() } else { "" }
    if ($decision -eq "reject") {
        Set-CpTags $c.Id @{ $TagStatus = "rejected" }
        return "REJECTED (kept)"
    }

    $detected = Get-TagDate $tags $TagDetected
    if (-not $detected) {
        Set-CpTags $c.Id @{ $TagStatus = "pending-review"; $TagDetected = $Today.ToString("yyyy-MM-dd") }
        return "NEW CANDIDATE"
    }

    if (-not $NeedApproval) {
        $age = ($Today - $detected).TotalDays
        if ($age -lt $GraceDays) { return "GRACE ({0} day(s) left, auto mode)" -f ($GraceDays - $age) }
        return Remove-Candidate $c
    }

    if ($decision -ne "approve") { return "PENDING REVIEW (since {0:yyyy-MM-dd})" -f $detected }

    if (-not $tags.ContainsKey($TagApprover) -or [string]::IsNullOrWhiteSpace($tags[$TagApprover])) {
        return "APPROVAL INVALID (missing $TagApprover tag)"
    }

    $approvedOn = Get-TagDate $tags $TagApprovedOn
    if (-not $approvedOn) {
        Set-CpTags $c.Id @{ $TagStatus = "approved-grace"; $TagApprovedOn = $Today.ToString("yyyy-MM-dd") }
        return "APPROVED by $($tags[$TagApprover]) - grace started"
    }

    $elapsed = ($Today - $approvedOn).TotalDays
    if ($elapsed -lt $GraceDays) { return "GRACE ({0} day(s) left)" -f ($GraceDays - $elapsed) }

    # Evidence re-check: the resource is in this run's candidate list, so it is still unused now.
    return Remove-Candidate $c
}

function Remove-Candidate {
    param($c)
    if ($Mode -ne "Enforce") { return "WOULD DELETE" }
    try {
        if ($c.Type -eq "EmptyResourceGroup") { Remove-AzResourceGroup -Name $c.Name -Force | Out-Null }
        else { Remove-AzResource -ResourceId $c.Id -Force | Out-Null }
        return "DELETED"
    }
    catch {
        return "DELETE FAILED ($($_.Exception.Message))"
    }
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

Write-Log "CloudPurge run $RunId  Mode=$Mode  RequireApproval=$NeedApproval  GraceDays=$GraceDays  Types=$($Types -join ',')"

Disable-AzContextAutosave -Scope Process | Out-Null
Connect-AzAccount -Identity | Out-Null

$subs = if ([string]::IsNullOrWhiteSpace($SubscriptionIds)) { @((Get-AzContext).Subscription.Id) }
        else { $SubscriptionIds.Split(",") | ForEach-Object { $_.Trim() } | Where-Object { $_ } }

$audit = New-Object System.Collections.Generic.List[object]

foreach ($subId in $subs) {
    Set-AzContext -SubscriptionId $subId | Out-Null
    Write-Log "Scanning subscription $subId"

    $script:ResourceGroups = @(Get-AzResourceGroup)
    $script:RgTags = @{}
    foreach ($rg in $script:ResourceGroups) { $script:RgTags[$rg.ResourceGroupName] = $rg.Tags }

    $candidates = @(Find-Candidates)
    $candidateIds = @{}
    foreach ($c in $candidates) { $candidateIds[$c.Id.ToLower()] = $true }
    Write-Log ("{0} unused resource(s) found" -f $candidates.Count)

    # Evidence changed: anything CloudPurge tagged earlier that is now in use gets reset,
    # which also cancels any approval it had.
    $tagged = @(Get-AzResource -TagName $TagStatus) +
              @($script:ResourceGroups | Where-Object { (ConvertTo-TagTable $_.Tags).ContainsKey($TagStatus) })
    foreach ($t in $tagged) {
        if ($candidateIds.ContainsKey($t.ResourceId.ToLower())) { continue }
        $outcome = "IN USE AGAIN - review reset"
        try { Clear-CpTags $t.ResourceId (ConvertTo-TagTable $t.Tags) }
        catch { $outcome = "RESET FAILED ($($_.Exception.Message))" }
        Write-Log "$outcome : $($t.ResourceId)"
        $audit.Add([pscustomobject]@{
            timestamp = $Now.ToString("o"); runId = $RunId; mode = $Mode; subscription = $subId
            type = "-"; name = $t.Name; resourceGroup = $t.ResourceGroupName; resourceId = $t.ResourceId
            evidence = "no longer matches an unused rule"; approver = $null; ticket = $null; outcome = $outcome
        })
    }

    foreach ($c in $candidates) {
        try { $outcome = Invoke-Decision $c }
        catch { $outcome = "ERROR ($($_.Exception.Message))" }

        Write-Log ("{0,-18} {1,-36} RG={2,-24} {3}" -f $c.Type, $c.Name, $c.ResourceGroupName, $outcome)
        $audit.Add([pscustomobject]@{
            timestamp = $Now.ToString("o"); runId = $RunId; mode = $Mode; subscription = $subId
            type = $c.Type; name = $c.Name; resourceGroup = $c.ResourceGroupName; resourceId = $c.Id
            evidence = $c.Evidence; approver = $c.Tags[$TagApprover]; ticket = $c.Tags[$TagTicket]
            outcome = $outcome
        })
    }
}

Write-Log "----- Summary -----"
$audit | Group-Object { ($_.outcome -split "[ (]")[0] } | Sort-Object Name | ForEach-Object {
    Write-Log ("{0,-10} {1}" -f $_.Name, $_.Count)
}

# Audit log: one JSON file per run, written with the managed identity (no keys)
if (-not [string]::IsNullOrWhiteSpace($AuditStorageAccount)) {
    try {
        $file = Join-Path ([System.IO.Path]::GetTempPath()) "cloudpurge-$RunId.json"
        $audit | ConvertTo-Json -Depth 4 -AsArray | Set-Content -Path $file -Encoding utf8
        $ctx  = New-AzStorageContext -StorageAccountName $AuditStorageAccount -UseConnectedAccount
        $blob = "{0}/{1}-{2}.json" -f $Now.ToString("yyyy/MM/dd"), $RunId, $Mode.ToLower()
        Set-AzStorageBlobContent -File $file -Container $AuditContainer -Blob $blob -Context $ctx -Force | Out-Null
        Write-Log "Audit log written to $AuditStorageAccount/$AuditContainer/$blob"
    }
    catch {
        Write-Log "Could not write audit log: $($_.Exception.Message)" "WARN"
    }
}

Write-Log "CloudPurge run finished."
