"""SQLite-backed review register with append-only decision history.

This module records decisions only. It deliberately contains no Azure delete API.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def utc_now() -> datetime:
    """Return an aware UTC timestamp (kept as a function for deterministic tests)."""
    return datetime.now(timezone.utc)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def _fingerprint(item: dict[str, Any]) -> str:
    """Bind a review decision to the exact inventory evidence that was assessed."""
    material = {
        key: item.get(key)
        for key in (
            "id", "name", "type", "location", "resourceGroup", "subscriptionId",
            "tags", "properties", "assessment", "signal", "reason",
        )
    }
    return hashlib.sha256(_canonical_json(material).encode("utf-8")).hexdigest()


class ApprovalStore:
    """Persist candidate state and an append-only audit trail in SQLite."""

    def __init__(self, database_path: str | Path = "data/cloudpurge.db") -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS candidates (
                    resource_id TEXT PRIMARY KEY,
                    resource_json TEXT NOT NULL,
                    assessment TEXT NOT NULL,
                    signal TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    fingerprint TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL,
                    discovered_at TEXT NOT NULL,
                    first_seen_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL,
                    decision TEXT,
                    approver TEXT,
                    ticket TEXT,
                    decided_at TEXT,
                    not_before TEXT,
                    approval_expires_at TEXT
                )
                """
            )
            # Small forward-compatible migration for databases created by v0.1.0.
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(candidates)")
            }
            migrations = {
                "fingerprint": "TEXT NOT NULL DEFAULT ''",
                "discovered_at": "TEXT",
                "first_seen_at": "TEXT",
                "last_seen_at": "TEXT",
            }
            for column, definition in migrations.items():
                if column not in columns:
                    connection.execute(
                        f"ALTER TABLE candidates ADD COLUMN {column} {definition}"
                    )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    resource_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    actor TEXT,
                    ticket TEXT,
                    details_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL
                )
                """
            )
            # Populate timestamps when opening a database from the initial starter.
            connection.execute(
                "UPDATE candidates SET discovered_at = COALESCE(discovered_at, first_seen_at) "
                "WHERE discovered_at IS NULL"
            )
            connection.execute(
                "UPDATE candidates SET first_seen_at = COALESCE(first_seen_at, discovered_at) "
                "WHERE first_seen_at IS NULL"
            )
            connection.execute(
                "UPDATE candidates SET last_seen_at = COALESCE(last_seen_at, discovered_at) "
                "WHERE last_seen_at IS NULL"
            )

    @staticmethod
    def _append_event(
        connection: sqlite3.Connection,
        resource_id: str,
        event_type: str,
        occurred_at: str,
        actor: str | None = None,
        ticket: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        connection.execute(
            """
            INSERT INTO audit_events
                (resource_id, event_type, actor, ticket, details_json, occurred_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (resource_id, event_type, actor, ticket, _canonical_json(details or {}), occurred_at),
        )

    def upsert_candidate(self, item: dict[str, Any]) -> dict[str, Any]:
        """Store the latest evidence and invalidate decisions when it changes."""
        resource_id = str(item.get("id", "")).strip()
        assessment = str(item.get("assessment", "")).strip()
        if not resource_id:
            raise ValueError("Candidate is missing its Azure resource ID.")
        if not assessment:
            raise ValueError("Candidate is missing its assessment.")

        now = utc_now().isoformat()
        fingerprint = _fingerprint(item)
        next_status = "PENDING_REVIEW" if assessment == "NEEDS_REVIEW" else assessment

        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT * FROM candidates WHERE resource_id = ?", (resource_id,)
            ).fetchone()

            if existing is None:
                connection.execute(
                    """
                    INSERT INTO candidates (
                        resource_id, resource_json, assessment, signal, reason, fingerprint,
                        status, discovered_at, first_seen_at, last_seen_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        resource_id, _canonical_json(item), assessment, item.get("signal", ""),
                        item.get("reason", ""), fingerprint, next_status, now, now, now,
                    ),
                )
                self._append_event(
                    connection, resource_id, "DISCOVERED", now,
                    details={"assessment": assessment, "fingerprint": fingerprint},
                )
            else:
                changed = existing["fingerprint"] != fingerprint
                has_decision = existing["decision"] is not None
                if changed:
                    connection.execute(
                        """
                        UPDATE candidates SET resource_json=?, assessment=?, signal=?, reason=?,
                            fingerprint=?, status=?, last_seen_at=?, decision=NULL, approver=NULL,
                            ticket=NULL, decided_at=NULL, not_before=NULL, approval_expires_at=NULL
                        WHERE resource_id=?
                        """,
                        (
                            _canonical_json(item), assessment, item.get("signal", ""),
                            item.get("reason", ""), fingerprint, next_status, now, resource_id,
                        ),
                    )
                    self._append_event(
                        connection, resource_id, "EVIDENCE_CHANGED_REVIEW_RESET", now,
                        details={
                            "previous_fingerprint": existing["fingerprint"],
                            "current_fingerprint": fingerprint,
                            "previous_status": existing["status"],
                            "new_status": next_status,
                            "previous_decision_invalidated": has_decision,
                        },
                    )
                else:
                    # Refresh last-seen time without altering an unchanged human decision.
                    connection.execute(
                        """
                        UPDATE candidates SET resource_json=?, assessment=?, signal=?, reason=?,
                            last_seen_at=? WHERE resource_id=?
                        """,
                        (
                            _canonical_json(item), assessment, item.get("signal", ""),
                            item.get("reason", ""), now, resource_id,
                        ),
                    )
            row = connection.execute(
                "SELECT * FROM candidates WHERE resource_id = ?", (resource_id,)
            ).fetchone()
        return dict(row)

    def decide(
        self,
        resource_id: str,
        decision: str,
        approver: str,
        ticket: str,
        grace_hours: int = 72,
        expiry_days: int = 7,
    ) -> dict[str, Any]:
        """Record one explicit decision for the current candidate snapshot."""
        decision = decision.strip().casefold()
        approver = approver.strip()
        ticket = ticket.strip()
        if decision not in {"approve", "reject"}:
            raise ValueError("Decision must be 'approve' or 'reject'.")
        if not approver or not ticket:
            raise ValueError("Approver name and change/ticket reference are both required.")
        if len(approver) > 120 or len(ticket) > 128:
            raise ValueError("Approver name must be <= 120 characters and ticket <= 128.")
        if grace_hours < 0 or expiry_days < 1:
            raise ValueError("Grace hours must be >= 0 and expiry days must be >= 1.")
        if decision == "approve" and grace_hours >= expiry_days * 24:
            raise ValueError("Approval expiry must be later than the end of the grace period.")

        now_dt = utc_now()
        now = now_dt.isoformat()
        status = "APPROVED_PENDING_GRACE" if decision == "approve" else "REJECTED"
        not_before = None
        expires = None
        if decision == "approve":
            not_before = (now_dt + timedelta(hours=grace_hours)).isoformat()
            expires = (now_dt + timedelta(days=expiry_days)).isoformat()

        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT assessment, status, fingerprint FROM candidates WHERE resource_id = ?",
                (resource_id,),
            ).fetchone()
            if row is None:
                raise KeyError(f"Candidate not found: {resource_id}")
            if row["assessment"] != "NEEDS_REVIEW":
                raise ValueError("Only NEEDS_REVIEW candidates can receive a decision.")
            if row["status"] != "PENDING_REVIEW":
                raise ValueError(
                    f"Candidate is not awaiting review (current status: {row['status']}). "
                    "A new inventory scan may be required."
                )

            connection.execute(
                """
                UPDATE candidates SET status=?, decision=?, approver=?, ticket=?, decided_at=?,
                    not_before=?, approval_expires_at=? WHERE resource_id=?
                """,
                (status, decision.upper(), approver, ticket, now, not_before, expires, resource_id),
            )
            self._append_event(
                connection, resource_id, f"DECISION_{decision.upper()}", now,
                actor=approver, ticket=ticket,
                details={
                    "grace_hours": grace_hours if decision == "approve" else None,
                    "expiry_days": expiry_days if decision == "approve" else None,
                    "fingerprint": row["fingerprint"],
                },
            )
            updated = connection.execute(
                "SELECT * FROM candidates WHERE resource_id = ?", (resource_id,)
            ).fetchone()
        return dict(updated)

    def cancel_approval(self, resource_id: str, actor: str, reason: str) -> dict[str, Any]:
        """Cancel an approval before a future cleanup executor could act on it."""
        actor, reason = actor.strip(), reason.strip()
        if not actor or not reason:
            raise ValueError("Cancellation actor and reason are required.")
        now = utc_now().isoformat()
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT status, ticket, not_before, approval_expires_at "
                "FROM candidates WHERE resource_id = ?", (resource_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"Candidate not found: {resource_id}")
            if row["status"] != "APPROVED_PENDING_GRACE":
                raise ValueError("Only approvals still in the grace period can be cancelled.")
            now_dt = datetime.fromisoformat(now)
            if not row["not_before"] or now_dt >= datetime.fromisoformat(row["not_before"]):
                raise ValueError(
                    "The grace period has ended; this approval can no longer be cancelled here."
                )
            if (
                row["approval_expires_at"]
                and now_dt > datetime.fromisoformat(row["approval_expires_at"])
            ):
                raise ValueError("This approval has expired and cannot be cancelled.")
            connection.execute(
                "UPDATE candidates SET status='CANCELLED', decision='CANCEL' WHERE resource_id=?",
                (resource_id,),
            )
            self._append_event(
                connection, resource_id, "APPROVAL_CANCELLED", now,
                actor=actor, ticket=row["ticket"], details={"reason": reason},
            )
            updated = connection.execute(
                "SELECT * FROM candidates WHERE resource_id = ?", (resource_id,)
            ).fetchone()
        return dict(updated)

    def list_candidates(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT resource_id, assessment, signal, reason, status,
                       first_seen_at, last_seen_at
                FROM candidates ORDER BY last_seen_at DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def list_approvals(self) -> list[dict[str, Any]]:
        now = utc_now()
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT resource_id, status, decision, approver, ticket, decided_at,
                       not_before, approval_expires_at
                FROM candidates WHERE decision IS NOT NULL ORDER BY decided_at DESC
                """
            ).fetchall()
        approvals: list[dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            if item["status"] == "APPROVED_PENDING_GRACE":
                not_before = datetime.fromisoformat(item["not_before"])
                expires = datetime.fromisoformat(item["approval_expires_at"])
                if now > expires:
                    effective_status = "APPROVAL_EXPIRED"
                elif now >= not_before:
                    effective_status = "APPROVED_READY_FOR_REVALIDATION"
                else:
                    effective_status = "APPROVED_PENDING_GRACE"
            else:
                effective_status = item["status"]
            item["effective_status"] = effective_status
            approvals.append(item)
        return approvals

    def list_audit_events(self, resource_id: str | None = None) -> list[dict[str, Any]]:
        query = (
            "SELECT event_id, resource_id, event_type, actor, ticket, details_json, occurred_at "
            "FROM audit_events"
        )
        parameters: tuple[Any, ...] = ()
        if resource_id:
            query += " WHERE resource_id = ?"
            parameters = (resource_id,)
        query += " ORDER BY event_id ASC"
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [
            {**dict(row), "details": json.loads(row["details_json"])}
            for row in rows
        ]
