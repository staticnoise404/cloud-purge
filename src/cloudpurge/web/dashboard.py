"""Read-only dashboard queries built on the existing domain policy."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cloudpurge.models import ResourceRecord
from cloudpurge.policy import assess_inventory


def build_dashboard(inventory_path: Path) -> dict[str, Any]:
    """Load synthetic inventory and return presentation-ready assessment data."""
    try:
        raw = json.loads(inventory_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Synthetic inventory not found: {inventory_path}") from exc
    if not isinstance(raw, list) or any(not isinstance(item, dict) for item in raw):
        raise ValueError("Inventory JSON must contain a top-level array of objects.")

    records = [ResourceRecord.from_mapping(item) for item in raw]
    results = [result.to_dict() for result in assess_inventory(records)]
    counts = {status: 0 for status in ("NEEDS_REVIEW", "PROTECTED", "IN_USE", "NOT_EVALUATED")}
    for item in results:
        counts[item["assessment"]] = counts.get(item["assessment"], 0) + 1

    return {
        "total_resources": len(results),
        "needs_review": counts["NEEDS_REVIEW"],
        "protected": counts["PROTECTED"],
        "in_use": counts["IN_USE"],
        "not_evaluated": counts["NOT_EVALUATED"],
        "resources": results,
    }
