"""Command-line interface for the local CloudPurge portfolio simulation."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .approvals import ApprovalStore
from .models import ResourceRecord
from .policy import assess_inventory

DEFAULT_DATABASE = Path(os.getenv("CLOUDPURGE_DATABASE_PATH", "data/cloudpurge.db"))
TABLE_WIDTHS = (28, 34, 24, 58)


def _load_records(path: Path) -> list[ResourceRecord]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Input file not found: {path}") from exc
    if not isinstance(raw, list) or any(not isinstance(item, dict) for item in raw):
        raise ValueError("Inventory JSON must contain a top-level array of objects.")
    return [ResourceRecord.from_mapping(item) for item in raw]


def _write_report(path: Path, result: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _clip(value: Any, width: int) -> str:
    text = str(value if value is not None else "-").replace("\n", " ")
    return text if len(text) <= width else text[: width - 3] + "..."


def _print_table(headers: tuple[str, ...], rows: list[tuple[Any, ...]],
                 widths: tuple[int, ...]) -> None:
    def line(left: str, middle: str, right: str) -> str:
        return left + middle.join("-" * (width + 2) for width in widths) + right

    print(line("+", "+", "+"))
    print("| " + " | ".join(_clip(value, width).ljust(width)
                            for value, width in zip(headers, widths, strict=False)) + " |")
    print(line("+", "+", "+"))
    for row in rows:
        print("| " + " | ".join(_clip(value, width).ljust(width)
                                for value, width in zip(row, widths, strict=False)) + " |")
    print(line("+", "+", "+"))


def _print_dashboard(results: list[dict[str, Any]], store: ApprovalStore,
                     output: Path, database: Path) -> None:
    assessment_counts: dict[str, int] = {}
    for item in results:
        status = item["assessment"]
        assessment_counts[status] = assessment_counts.get(status, 0) + 1

    candidates = store.list_candidates()
    approvals = store.list_approvals()
    approval_counts: dict[str, int] = {
        "PENDING REVIEW": sum(item["status"] == "PENDING_REVIEW" for item in candidates),
        "APPROVED (GRACE)": 0,
        "READY FOR REVALIDATION": 0,
        "REJECTED": 0,
        "EXPIRED": 0,
        "CANCELLED": 0,
    }
    for item in approvals:
        status = item["effective_status"]
        if status == "APPROVED_PENDING_GRACE":
            approval_counts["APPROVED (GRACE)"] += 1
        elif status == "APPROVED_READY_FOR_REVALIDATION":
            approval_counts["READY FOR REVALIDATION"] += 1
        elif status == "REJECTED":
            approval_counts["REJECTED"] += 1
        elif status == "APPROVAL_EXPIRED":
            approval_counts["EXPIRED"] += 1
        elif status == "CANCELLED":
            approval_counts["CANCELLED"] += 1

    print()
    print("=" * 112)
    print("  CLOUDPURGE | RESOURCE HYGIENE REVIEW")
    print("  DISCOVER  >  ASSESS  >  HUMAN REVIEW  >  AUDIT")
    print("=" * 112)
    print("  SIMULATION ONLY  |  NO AZURE CONNECTION  |  NO DELETION")
    print("-" * 112)
    print(f"  Resources assessed : {len(results)}")
    print("  Assessment summary : " + "  |  ".join(
        f"{name}: {count}" for name, count in sorted(assessment_counts.items())
    ))
    print()
    print("  RESOURCE ASSESSMENTS")
    resource_rows = [
        (item["name"], item["type"].split("/")[-1], item["assessment"], item["reason"])
        for item in results
    ]
    _print_table(("RESOURCE", "TYPE", "ASSESSMENT", "REASON"),
                 resource_rows, TABLE_WIDTHS)
    print()
    print("  APPROVAL WORKFLOW SUMMARY")
    for label, count in approval_counts.items():
        print(f"  {label:<25} {count:>4}")
    print()
    print(f"  JSON report : {output}")
    print(f"  SQLite DB   : {database}")
    print("-" * 112)
    print("  SAFETY: Approval records a simulated decision only. No resource can be deleted.")
    print("=" * 112)


def run_assessment(records: list[ResourceRecord], output: Path, database: Path) -> int:
    results = [result.to_dict() for result in assess_inventory(records)]
    _write_report(output, results)
    store = ApprovalStore(database)
    for item in results:
        store.upsert_candidate(item)
    _print_dashboard(results, store, output, database)
    return 0


def _add_database_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE,
                        help=f"Local SQLite review database (default: {DEFAULT_DATABASE})")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cloudpurge",
        description="Simulated Azure resource hygiene with mandatory human review.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="Assess synthetic resource inventory locally")
    demo.add_argument("--input", type=Path, default=Path("data/sample_inventory.json"))
    demo.add_argument("--output", type=Path, default=Path("data/demo-report.json"))
    _add_database_argument(demo)

    candidates = sub.add_parser("candidates", help="List simulated resources and review status")
    _add_database_argument(candidates)

    approvals = sub.add_parser("approvals", help="List local approval/rejection decisions")
    _add_database_argument(approvals)

    audit = sub.add_parser("audit", help="Show local discovery and decision history")
    audit.add_argument("--resource-id", default=None)
    _add_database_argument(audit)

    decide = sub.add_parser("decide", help="Manually approve or reject a review candidate")
    decide.add_argument("--resource-id", required=True)
    decide.add_argument("--decision", required=True, choices=["approve", "reject"])
    decide.add_argument("--approver", required=True)
    decide.add_argument("--ticket", required=True, help="Demo change/ticket reference")
    decide.add_argument("--grace-hours", type=int, default=72)
    decide.add_argument("--expiry-days", type=int, default=7)
    _add_database_argument(decide)

    cancel = sub.add_parser("cancel", help="Cancel a demo approval during its grace period")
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
        store = ApprovalStore(args.database)
        if args.command == "candidates":
            rows = store.list_candidates()
            _print_table(("RESOURCE ID", "ASSESSMENT", "SIGNAL", "STATUS"),
                         [(row["resource_id"], row["assessment"], row["signal"], row["status"])
                          for row in rows],
                         (42, 22, 34, 24))
        elif args.command == "approvals":
            rows = store.list_approvals()
            _print_table(("RESOURCE ID", "DECISION", "APPROVER", "STATUS"),
                         [(row["resource_id"], row["decision"], row["approver"],
                           row["effective_status"]) for row in rows],
                         (42, 16, 24, 30))
        elif args.command == "audit":
            print(json.dumps(store.list_audit_events(args.resource_id), indent=2))
        elif args.command == "decide":
            result = store.decide(
                resource_id=args.resource_id, decision=args.decision,
                approver=args.approver, ticket=args.ticket,
                grace_hours=args.grace_hours, expiry_days=args.expiry_days,
            )
            print(json.dumps(result, indent=2))
            print("\nDemo decision recorded. No Azure connection or deletion is possible.")
        elif args.command == "cancel":
            result = store.cancel_approval(
                resource_id=args.resource_id, actor=args.actor, reason=args.reason
            )
            print(json.dumps(result, indent=2))
            print("\nDemo approval cancelled. No Azure connection or deletion is possible.")
        return 0
    except (ValueError, KeyError, FileNotFoundError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
