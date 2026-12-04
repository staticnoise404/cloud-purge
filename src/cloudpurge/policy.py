"""Conservative, resource-type-specific discovery rules.

These rules produce review candidates only. They never authorize deletion.
"""
from __future__ import annotations

from .models import Assessment, AssessmentResult, ResourceRecord

PROTECTED_TAGS = {"cloudpurge-exclude", "cloudpurge-protect"}
TRUTHY = {"true", "yes", "1"}


def is_protected(resource: ResourceRecord) -> bool:
    tags = {key.casefold(): value.casefold() for key, value in resource.tags.items()}
    return any(tags.get(tag, "") in TRUTHY for tag in PROTECTED_TAGS)


def assess_resource(resource: ResourceRecord) -> AssessmentResult:
    """Return a conservative assessment; never label an item deletion-safe."""
    if is_protected(resource):
        return AssessmentResult(
            resource, Assessment.PROTECTED, "protection_tag",
            "Resource has a CloudPurge exclusion/protection tag.",
        )

    resource_type = resource.type.casefold()
    properties = resource.properties

    if resource_type == "microsoft.compute/disks":
        disk_state = str(properties.get("diskState", "")).casefold()
        if disk_state == "unattached":
            return AssessmentResult(
                resource, Assessment.NEEDS_REVIEW, "managed_disk_unattached",
                "Azure reports the managed disk as Unattached. "
                "Verify retention, backup, recovery, and owner requirements.",
            )
        if disk_state:
            return AssessmentResult(
                resource, Assessment.IN_USE, "managed_disk_state",
                f"Disk state is '{properties.get('diskState')}', not Unattached.",
            )
        return AssessmentResult(
            resource, Assessment.NOT_EVALUATED, "managed_disk_state_missing",
            "Disk state is missing; no candidate decision can be made.",
        )

    if resource_type == "microsoft.network/publicipaddresses":
        if "ipConfiguration" not in properties:
            return AssessmentResult(
                resource, Assessment.NOT_EVALUATED, "public_ip_association_missing",
                "The ipConfiguration property is missing from the inventory response; "
                "association status is unknown.",
            )
        if properties["ipConfiguration"] is None:
            return AssessmentResult(
                resource, Assessment.NEEDS_REVIEW, "public_ip_unassociated",
                "No ipConfiguration association is visible. Check load balancers, gateways, "
                "NAT, reservations, and service references before any action.",
            )
        return AssessmentResult(
            resource, Assessment.IN_USE, "public_ip_associated",
            "An ipConfiguration association is present.",
        )

    if resource_type == "microsoft.network/networkinterfaces":
        if "virtualMachine" not in properties:
            return AssessmentResult(
                resource, Assessment.NOT_EVALUATED, "nic_vm_association_missing",
                "The virtualMachine property is missing from the inventory response; "
                "association status is unknown.",
            )
        if properties["virtualMachine"] is None:
            return AssessmentResult(
                resource, Assessment.NEEDS_REVIEW, "nic_without_vm_association",
                "No virtualMachine association is visible. Check VM scale sets, managed "
                "services, IP configurations, and other dependencies.",
            )
        return AssessmentResult(
            resource, Assessment.IN_USE, "nic_vm_association",
            "A virtualMachine association is present.",
        )

    return AssessmentResult(
        resource, Assessment.NOT_EVALUATED, "no_policy",
        "No resource-specific usage and dependency policy has been implemented for this type.",
    )


def assess_inventory(resources: list[ResourceRecord]) -> list[AssessmentResult]:
    return [assess_resource(resource) for resource in resources]
