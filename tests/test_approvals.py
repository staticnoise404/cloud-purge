from datetime import datetime, timedelta, timezone

import pytest

from cloudpurge.approvals import ApprovalStore


def candidate(**overrides):
    item = {
        "id": "/subscriptions/sub/resourceGroups/rg/providers/Microsoft.Compute/disks/disk1",
        "name": "disk1",
        "type": "Microsoft.Compute/disks",
        "assessment": "NEEDS_REVIEW",
        "signal": "managed_disk_unattached",
        "reason": "Unattached disk; verify retention.",
        "properties": {"diskState": "Unattached", "diskSizeGB": 32},
        "tags": {"environment": "lab"},
    }
    item.update(overrides)
    return item


def test_approval_requires_approver_and_ticket(tmp_path):
    store = ApprovalStore(tmp_path / "approvals.db")
    item = candidate()
    store.upsert_candidate(item)
    with pytest.raises(ValueError, match="Approver name"):
        store.decide(item["id"], "approve", "", "CHG-1")
    with pytest.raises(ValueError, match="Approver name"):
        store.decide(item["id"], "approve", "Rishi", " ")


def test_approval_records_grace_period_and_expiry(tmp_path):
    store = ApprovalStore(tmp_path / "approvals.db")
    item = candidate()
    store.upsert_candidate(item)
    result = store.decide(item["id"], "approve", "Rishi", "CHG-123", grace_hours=72)
    assert result["status"] == "APPROVED_PENDING_GRACE"
    assert result["approver"] == "Rishi"
    assert result["ticket"] == "CHG-123"
    assert result["not_before"]
    assert result["approval_expires_at"]
    assert store.list_audit_events(item["id"])[-1]["event_type"] == "DECISION_APPROVE"


def test_rejection_is_recorded(tmp_path):
    store = ApprovalStore(tmp_path / "approvals.db")
    item = candidate()
    store.upsert_candidate(item)
    result = store.decide(item["id"], "reject", "Rishi", "CHG-124")
    assert result["status"] == "REJECTED"
    assert store.list_approvals()[0]["effective_status"] == "REJECTED"


def test_only_review_candidates_can_be_decided(tmp_path):
    store = ApprovalStore(tmp_path / "approvals.db")
    item = candidate(assessment="NOT_EVALUATED")
    store.upsert_candidate(item)
    with pytest.raises(ValueError, match="Only NEEDS_REVIEW"):
        store.decide(item["id"], "approve", "Rishi", "CHG-125")


def test_decision_cannot_be_overwritten(tmp_path):
    store = ApprovalStore(tmp_path / "approvals.db")
    item = candidate()
    store.upsert_candidate(item)
    store.decide(item["id"], "reject", "Rishi", "CHG-126")
    with pytest.raises(ValueError, match="not awaiting review"):
        store.decide(item["id"], "approve", "Rishi", "CHG-127")


def test_changed_inventory_evidence_invalidates_old_approval(tmp_path):
    store = ApprovalStore(tmp_path / "approvals.db")
    item = candidate()
    store.upsert_candidate(item)
    store.decide(item["id"], "approve", "Rishi", "CHG-128")
    changed = candidate(properties={"diskState": "Attached", "diskSizeGB": 32}, assessment="IN_USE")
    updated = store.upsert_candidate(changed)
    assert updated["status"] == "IN_USE"
    assert updated["decision"] is None
    assert updated["approval_expires_at"] is None
    events = store.list_audit_events(item["id"])
    assert events[-1]["event_type"] == "EVIDENCE_CHANGED_REVIEW_RESET"
    assert events[-1]["details"]["previous_decision_invalidated"] is True


def test_unchanged_rescan_does_not_reset_approval(tmp_path):
    store = ApprovalStore(tmp_path / "approvals.db")
    item = candidate()
    store.upsert_candidate(item)
    approved = store.decide(item["id"], "approve", "Rishi", "CHG-129")
    rescanned = store.upsert_candidate(item)
    assert rescanned["status"] == approved["status"]
    assert rescanned["decision"] == "APPROVE"


def test_cancel_approval_during_grace_period(tmp_path):
    store = ApprovalStore(tmp_path / "approvals.db")
    item = candidate()
    store.upsert_candidate(item)
    store.decide(item["id"], "approve", "Rishi", "CHG-130", grace_hours=72)
    cancelled = store.cancel_approval(item["id"], "Rishi", "Change window withdrawn")
    assert cancelled["status"] == "CANCELLED"
    assert store.list_audit_events(item["id"])[-1]["event_type"] == "APPROVAL_CANCELLED"


def test_cancel_rejected_after_grace_period(tmp_path, monkeypatch):
    store = ApprovalStore(tmp_path / "approvals.db")
    item = candidate()
    store.upsert_candidate(item)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    monkeypatch.setattr("cloudpurge.approvals.utc_now", lambda: start)
    store.decide(item["id"], "approve", "Rishi", "CHG-131", grace_hours=1)
    monkeypatch.setattr("cloudpurge.approvals.utc_now", lambda: start + timedelta(hours=2))
    with pytest.raises(ValueError, match="grace period has ended"):
        store.cancel_approval(item["id"], "Rishi", "Too late")


def test_approval_expiry_is_calculated_dynamically(tmp_path, monkeypatch):
    store = ApprovalStore(tmp_path / "approvals.db")
    item = candidate()
    store.upsert_candidate(item)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    monkeypatch.setattr("cloudpurge.approvals.utc_now", lambda: start)
    store.decide(item["id"], "approve", "Rishi", "CHG-132", grace_hours=1, expiry_days=2)
    monkeypatch.setattr("cloudpurge.approvals.utc_now", lambda: start + timedelta(hours=1))
    assert store.list_approvals()[0]["effective_status"] == "APPROVED_READY_FOR_REVALIDATION"
    monkeypatch.setattr("cloudpurge.approvals.utc_now", lambda: start + timedelta(days=3))
    assert store.list_approvals()[0]["effective_status"] == "APPROVAL_EXPIRED"


def test_expiry_must_be_after_grace_period(tmp_path):
    store = ApprovalStore(tmp_path / "approvals.db")
    item = candidate()
    store.upsert_candidate(item)
    with pytest.raises(ValueError, match="expiry must be later"):
        store.decide(item["id"], "approve", "Rishi", "CHG-133", grace_hours=48, expiry_days=2)


def test_cli_does_not_offer_a_delete_command():
    from cloudpurge.cli import build_parser
    with pytest.raises(SystemExit):
        build_parser().parse_args(["delete", "--resource-id", candidate()["id"]])


def test_migrates_database_from_initial_starter_schema(tmp_path):
    import sqlite3

    database = tmp_path / "legacy.db"
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            CREATE TABLE candidates (
                resource_id TEXT PRIMARY KEY,
                resource_json TEXT NOT NULL,
                assessment TEXT NOT NULL,
                signal TEXT NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDING_REVIEW',
                discovered_at TEXT NOT NULL,
                decision TEXT,
                approver TEXT,
                ticket TEXT,
                decided_at TEXT,
                not_before TEXT,
                approval_expires_at TEXT
            )
            """
        )
        connection.execute(
            """INSERT INTO candidates (
                resource_id, resource_json, assessment, signal, reason, status, discovered_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                candidate()["id"], "{}", "NEEDS_REVIEW", "old", "legacy record",
                "PENDING_REVIEW", "2026-01-01T00:00:00+00:00",
            ),
        )
    store = ApprovalStore(database)
    migrated = store.upsert_candidate(candidate())
    assert migrated["status"] == "PENDING_REVIEW"
    assert migrated["first_seen_at"] is not None
    assert migrated["last_seen_at"] is not None
