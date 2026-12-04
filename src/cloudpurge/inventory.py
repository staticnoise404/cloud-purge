"""Read-only Azure Resource Graph inventory client with continuation paging."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

QUERY = """Resources
| project id, name, type, location, resourceGroup, subscriptionId, tags, properties
| order by id asc
"""
PAGE_SIZE = 1000


def _value(response: Any, *names: str, default: Any = None) -> Any:
    for name in names:
        if isinstance(response, Mapping) and name in response:
            return response[name]
        if hasattr(response, name):
            return getattr(response, name)
    return default


def collect_pages(
    fetch_page: Callable[[dict[str, Any]], Any],
    page_size: int = PAGE_SIZE,
    max_pages: int = 10_000,
) -> list[dict[str, Any]]:
    """Collect every page, failing closed if Azure indicates incomplete results."""
    if page_size < 1 or page_size > 1000:
        raise ValueError("Azure Resource Graph page size must be between 1 and 1000.")
    if max_pages < 1:
        raise ValueError("max_pages must be at least 1.")

    rows: list[dict[str, Any]] = []
    options: dict[str, Any] = {"$top": page_size}
    seen_tokens: set[str] = set()

    for _ in range(max_pages):
        response = fetch_page(options)
        data = _value(response, "data", default=[])
        if not isinstance(data, list):
            raise RuntimeError("Azure Resource Graph returned an unexpected data payload.")
        rows.extend(data)

        token = _value(response, "skip_token", "$skipToken", "skipToken")
        truncated = str(
            _value(response, "result_truncated", "resultTruncated", default="false")
        ).casefold() == "true"

        if token:
            token = str(token)
            if token in seen_tokens:
                raise RuntimeError("Azure Resource Graph returned a repeated paging token.")
            seen_tokens.add(token)
            options = {"$skipToken": token}
            continue
        if truncated:
            raise RuntimeError(
                "Azure Resource Graph reported truncated results without a continuation token. "
                "The inventory is incomplete; CloudPurge will not assess it."
            )
        return rows

    raise RuntimeError(f"Azure Resource Graph exceeded the safety limit of {max_pages} pages.")


def query_resources(subscription_id: str) -> list[dict[str, Any]]:
    """Fetch a complete subscription inventory with DefaultAzureCredential.

    Azure packages are imported lazily so demo mode and unit tests do not need Azure access.
    The query is read-only and deliberately does not contain a Kusto limit operator.
    """
    subscription_id = subscription_id.strip() if subscription_id else ""
    if not subscription_id:
        raise ValueError("A subscription ID is required.")

    try:
        from azure.identity import DefaultAzureCredential
        from azure.mgmt.resourcegraph import ResourceGraphClient
    except ImportError as exc:
        raise RuntimeError(
            "Azure dependencies are missing. Run: pip install -e '.[azure]'"
        ) from exc

    credential = DefaultAzureCredential()
    client = ResourceGraphClient(credential=credential)

    def fetch_page(options: dict[str, Any]) -> Any:
        return client.resources(
            query={
                "subscriptions": [subscription_id],
                "query": QUERY,
                "options": options,
            }
        )

    try:
        return collect_pages(fetch_page)
    finally:
        close_client = getattr(client, "close", None)
        if callable(close_client):
            close_client()
        close_credential = getattr(credential, "close", None)
        if callable(close_credential):
            close_credential()
