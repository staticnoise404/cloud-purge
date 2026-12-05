from __future__ import annotations

import json

from fastapi.testclient import TestClient

from cloudpurge.web.app import create_app


def test_dashboard_renders_synthetic_inventory(tmp_path):
    inventory = tmp_path / "inventory.json"
    inventory.write_text(
        json.dumps([
            {
                "id": "/subscriptions/demo/resourceGroups/lab/providers/Microsoft.Compute/disks/demo-disk",
                "name": "demo-disk",
                "type": "Microsoft.Compute/disks",
                "location": "centralindia",
                "resourceGroup": "lab",
                "properties": {"diskState": "Unattached"},
            }
        ]),
        encoding="utf-8",
    )
    client = TestClient(create_app(inventory))

    response = client.get("/")

    assert response.status_code == 200
    assert "Control center" in response.text
    assert "demo-disk" in response.text
    assert "SIMULATION MODE IS ACTIVE" in response.text.upper()
    assert "NEEDS REVIEW" in response.text


def test_dashboard_api_returns_assessment_summary(tmp_path):
    inventory = tmp_path / "inventory.json"
    inventory.write_text("[]", encoding="utf-8")
    client = TestClient(create_app(inventory))

    response = client.get("/api/v1/dashboard")

    assert response.status_code == 200
    assert response.json()["total_resources"] == 0
    assert response.json()["resources"] == []


def test_health_endpoint_declares_local_simulation(tmp_path):
    inventory = tmp_path / "inventory.json"
    inventory.write_text("[]", encoding="utf-8")
    client = TestClient(create_app(inventory))

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "mode": "local-simulation"}
