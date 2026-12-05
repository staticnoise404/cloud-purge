"""Typed domain models used by CloudPurge."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Assessment(str, Enum):  # noqa: UP042 - keep str() output unchanged
    NEEDS_REVIEW = "NEEDS_REVIEW"
    PROTECTED = "PROTECTED"
    NOT_EVALUATED = "NOT_EVALUATED"
    IN_USE = "IN_USE"


@dataclass(frozen=True)
class ResourceRecord:
    """Normalized subset of an Azure Resource Graph resource record."""

    id: str
    name: str
    type: str
    location: str | None = None
    resource_group: str | None = None
    subscription_id: str | None = None
    tags: dict[str, str] = field(default_factory=dict)
    properties: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_mapping(cls, item: dict[str, Any]) -> ResourceRecord:
        if not isinstance(item, dict):
            raise ValueError("Inventory resource must be a JSON object.")
        resource_id = str(item.get("id", "")).strip()
        if not resource_id:
            raise ValueError("Resource record is missing its Azure resource 'id'.")
        if not resource_id.startswith("/subscriptions/"):
            raise ValueError(f"Resource ID is not a subscription-scoped Azure ID: {resource_id}")

        tags = item.get("tags", {})
        properties = item.get("properties", {})
        tags = {} if tags is None else tags
        properties = {} if properties is None else properties
        if not isinstance(tags, dict) or not isinstance(properties, dict):
            raise ValueError(f"Invalid tags/properties for resource {resource_id}")
        normalized_tags = {str(key): str(value) for key, value in tags.items()}
        return cls(
            id=resource_id,
            name=str(item.get("name") or resource_id.rstrip("/").rsplit("/", 1)[-1]),
            type=str(item.get("type") or "unknown"),
            location=str(item["location"]) if item.get("location") is not None else None,
            resource_group=(
                str(item.get("resourceGroup") or item.get("resource_group"))
                if item.get("resourceGroup") or item.get("resource_group") else None
            ),
            subscription_id=(
                str(item.get("subscriptionId") or item.get("subscription_id"))
                if item.get("subscriptionId") or item.get("subscription_id") else None
            ),
            tags=normalized_tags,
            properties=properties,
        )

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["resourceGroup"] = data.pop("resource_group")
        data["subscriptionId"] = data.pop("subscription_id")
        return data


@dataclass(frozen=True)
class AssessmentResult:
    resource: ResourceRecord
    status: Assessment
    signal: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            **self.resource.to_dict(),
            "assessment": self.status.value,
            "signal": self.signal,
            "reason": self.reason,
        }
