from cloudpurge.models import Assessment, ResourceRecord
from cloudpurge.policy import assess_resource


def resource(resource_type, properties=None, tags=None):
    return ResourceRecord(
        id="/subscriptions/sub/resourceGroups/rg/providers/test/item",
        name="item", type=resource_type, tags=tags or {}, properties=properties or {},
    )


def test_unattached_disk_is_review_candidate_not_delete_safe():
    result = assess_resource(resource("Microsoft.Compute/disks", {"diskState": "Unattached"}))
    assert result.status == Assessment.NEEDS_REVIEW
    assert "retention" in result.reason.lower()


def test_disk_not_unattached_is_not_candidate():
    result = assess_resource(resource("Microsoft.Compute/disks", {"diskState": "Attached"}))
    assert result.status == Assessment.IN_USE


def test_protection_tag_overrides_candidate_signal():
    result = assess_resource(resource(
        "Microsoft.Compute/disks", {"diskState": "Unattached"}, {"CloudPurge-Exclude": "TRUE"}
    ))
    assert result.status == Assessment.PROTECTED


def test_unassociated_public_ip_is_review_candidate():
    result = assess_resource(
        resource("Microsoft.Network/publicIPAddresses", {"ipConfiguration": None})
    )
    assert result.status == Assessment.NEEDS_REVIEW


def test_unknown_type_is_not_evaluated():
    result = assess_resource(resource("Microsoft.Storage/storageAccounts", {}))
    assert result.status == Assessment.NOT_EVALUATED


def test_missing_public_ip_association_property_is_unknown():
    result = assess_resource(resource("Microsoft.Network/publicIPAddresses", {}))
    assert result.status == Assessment.NOT_EVALUATED


def test_missing_nic_vm_property_is_unknown():
    result = assess_resource(resource("Microsoft.Network/networkInterfaces", {}))
    assert result.status == Assessment.NOT_EVALUATED


def test_nic_without_vm_association_is_review_candidate():
    result = assess_resource(
        resource("Microsoft.Network/networkInterfaces", {"virtualMachine": None})
    )
    assert result.status == Assessment.NEEDS_REVIEW
