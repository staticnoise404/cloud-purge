"""Command-line interface for read-only discovery and human review."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .approvals import ApprovalStore
from .inventory import query_resources
from .models import ResourceRecord
from .policy import assess_inventory

DEFAULT_DATABASE = Path(os.getenv("CLOUDPURGE_DATABASE_PATH", "data/cloudpurge.db"))


def _store(database: Path) -> ApprovalStore:
    return ApprovalStore(database)


def _load_records(path: Path) -> list[ResourceRecord]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Input file not found: {path}") from exc
    if not isinstance(raw, list):
        raise ValueError("Inventory JSON must contain a top-level array.")
    if any(not isinstance(item, dict) for item in raw):
        raise ValueError("Every inventory entry must be a JSON object.")
    return [ResourceRecord.from_mapping(item) for item in raw]


def _write_report(path: Path, result: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def run_assessment(
    records: list[ResourceRecord], output: Path, database: Path
) -> int:
    assessed = assess_inventory(records)
    results = [result.to_dict() for result in assessed]
    _write_report(output, results)

    store = _store(database)
    for item in results:
        store.upsert_candidate(item)

    counts: dict[str, int] = {}
    for item in results:
        key = item["assessment"]
        counts[key] = counts.get(key, 0) + 1

    print(json.dumps(
        {
            "resources_scanned": len(results),
            "assessment_counts": counts,
            "report": str(output),
            "database": str(database),
            "deletion_performed": False,
        },
        indent=2,
    ))
    return 0


def _add_database_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--database", type=Path, default=DEFAULT_DATABASE,
        help=f"SQLite review database (default: {DEFAULT_DATABASE})",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cloudpurge",
        description="Read-only Azure resource hygiene with mandatory human review.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="Assess sample/local inventory without Azure access")
    demo.add_argument("--input", type=Path, default=Path("data/sample_inventory.json"))
    demo.add_argument("--output", type=Path, default=Path("data/demo-report.json"))
    _add_database_argument(demo)

    scan = sub.add_parser("scan", help="Read-only Azure Resource Graph inventory")
    scan.add_argument("--subscription-id", default=None)
    scan.add_argument("--output", type=Path, default=Path("data/inventory-report.json"))
    _add_database_argument(scan)

    candidates = sub.add_parser(
        "candidates", help="List discovered resources and their review status"
    )
    _add_database_argument(candidates)

    approvals = sub.add_parser(
        "approvals", help="List approval/rejection decisions and effective status"
    )
    _add_database_argument(approvals)

    audit = sub.add_parser("audit", help="Show the append-only decision and discovery history")
    audit.add_argument("--resource-id", default=None)
    _add_database_argument(audit)

    decide = sub.add_parser("decide", help="Manually approve or reject a review candidate")
    decide.add_argument("--resource-id", required=True)
    decide.add_argument("--decision", required=True, choices=["approve", "reject"])
    decide.add_argument("--approver", required=True)
    decide.add_argument("--ticket", required=True, help="Change request or ticket reference")
    decide.add_argument("--grace-hours", type=int, default=72)
    decide.add_argument("--expiry-days", type=int, default=7)
    _add_database_argument(decide)

    cancel = sub.add_parser("cancel", help="Cancel an approval before its grace period ends")
    cancel.add_argument("--resource-id", required=True)
    cancel.add_argument("--actor", required=True)
    cancel.add_argument("--reason", required=True)
    _add_database_argument(cancel)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "demo":
            return run_assessment(_load_records(args.input), args.output, args.database)
        if args.command == "scan":
            subscription_id = args.subscription_id or os.getenv("AZURE_SUBSCRIPTION_ID")
            if not subscription_id:
                raise ValueError("Pass --subscription-id or set AZURE_SUBSCRIPTION_ID.")
            rows = query_resources(subscription_id)
            records = [ResourceRecord.from_mapping(item) for item in rows]
            return run_assessment(records, args.output, args.database)
        if args.command == "candidates":
            print(json.dumps(_store(args.database).list_candidates(), indent=2))
            return 0
        if args.command == "approvals":
            print(json.dumps(_store(args.database).list_approvals(), indent=2))
            return 0
        if args.command == "audit":
            print(json.dumps(_store(args.database).list_audit_events(args.resource_id), indent=2))
            return 0
        if args.command == "decide":
            result = _store(args.database).decide(
                resource_id=args.resource_id,
                decision=args.decision,
                approver=args.approver,
                ticket=args.ticket,
                grace_hours=args.grace_hours,
                expiry_days=args.expiry_days,
            )
            print(json.dumps(result, indent=2))
            print("\nDecision recorded. This version does not delete Azure resources.")
            return 0
        if args.command == "cancel":
            result = _store(args.database).cancel_approval(
                resource_id=args.resource_id, actor=args.actor, reason=args.reason
            )
            print(json.dumps(result, indent=2))
            print("\nApproval cancelled. This version does not delete Azure resources.")
            return 0
    except (ValueError, KeyError, FileNotFoundError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
