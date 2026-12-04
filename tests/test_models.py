import pytest

from cloudpurge.models import ResourceRecord


def test_resource_record_normalizes_resource_graph_fields():
    resource = ResourceRecord.from_mapping({
        "id": "/subscriptions/sub/resourceGroups/rg/providers/Microsoft.Compute/disks/disk1",
        "name": "disk1",
        "type": "Microsoft.Compute/disks",
        "resourceGroup": "rg",
        "subscriptionId": "sub",
        "tags": {"owner": "platform"},
        "properties": {"diskState": "Unattached"},
    })
    assert resource.resource_group == "rg"
    assert resource.subscription_id == "sub"
    assert resource.to_dict()["resourceGroup"] == "rg"


def test_resource_id_is_required():
    with pytest.raises(ValueError, match="missing its Azure resource"):
        ResourceRecord.from_mapping({"name": "disk1"})


def test_resource_id_must_be_subscription_scoped():
    with pytest.raises(ValueError, match="not a subscription-scoped"):
        ResourceRecord.from_mapping({"id": "/providers/Microsoft.Compute/disks/disk1"})


def test_tags_and_properties_must_be_objects():
    with pytest.raises(ValueError, match="Invalid tags/properties"):
        ResourceRecord.from_mapping({
            "id": "/subscriptions/sub/resourceGroups/rg/providers/Test/type/item",
            "tags": [],
        })
