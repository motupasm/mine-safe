import uuid

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from alerts.models import Alert, AlertRule
from monitoring.models import MineZone, Sensor, SensorReading

LIST_URL = "/api/alerts/"


def client_for(role, username=None):
    user = User.objects.create_user(
        username=username or f"{role}-user", password="test-pass-123", role=role
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return client, user


@pytest.fixture
def alert(db):
    zone = MineZone.objects.create(name="Level 2 Section 4")
    sensor = Sensor.objects.create(zone=zone, serial_number="CO-001", sensor_type="co")
    rule = AlertRule.objects.create(
        sensor_type="co", direction="above", warning_level=30, danger_level=60, evacuate_level=100
    )
    reading = SensorReading.objects.create(
        sensor=sensor, value=65, unit="ppm", recorded_at=timezone.now()
    )
    return Alert.objects.create(reading=reading, rule=rule, severity="danger")


def ack_url(alert):
    return f"/api/alerts/{alert.id}/acknowledge/"


def resolve_url(alert):
    return f"/api/alerts/{alert.id}/resolve/"


# --- reading alerts ---

def test_list_requires_login(alert):
    assert APIClient().get(LIST_URL).status_code == 401


def test_any_role_can_read_alerts(alert):
    client, _ = client_for("operator")
    response = client.get(LIST_URL)
    assert response.status_code == 200
    item = response.data["results"][0]
    assert item["sensor"] == "CO-001"
    assert item["zone"] == "Level 2 Section 4"
    assert item["severity"] == "danger"
    assert item["acknowledged_by"] is None


def test_filter_by_status(alert):
    client, _ = client_for("supervisor")
    assert len(client.get(LIST_URL, {"status": "open"}).data["results"]) == 1
    assert len(client.get(LIST_URL, {"status": "resolved"}).data["results"]) == 0


def test_bad_status_filter_is_rejected(alert):
    client, _ = client_for("supervisor")
    assert client.get(LIST_URL, {"status": "banana"}).status_code == 400


# --- acknowledging and resolving ---

def test_supervisor_can_acknowledge(alert):
    client, user = client_for("supervisor")
    response = client.post(ack_url(alert))
    assert response.status_code == 200
    alert.refresh_from_db()
    assert alert.status == Alert.Status.ACKNOWLEDGED
    assert alert.acknowledged_by == user
    assert alert.acknowledged_at is not None


def test_operator_cannot_acknowledge(alert):
    client, _ = client_for("operator")
    assert client.post(ack_url(alert)).status_code == 403
    alert.refresh_from_db()
    assert alert.status == Alert.Status.OPEN


def test_cannot_acknowledge_twice(alert):
    client, _ = client_for("supervisor")
    client.post(ack_url(alert))
    assert client.post(ack_url(alert)).status_code == 409


def test_cannot_resolve_before_acknowledging(alert):
    client, _ = client_for("supervisor")
    assert client.post(resolve_url(alert)).status_code == 409


def test_resolve_records_who_and_when(alert):
    client, user = client_for("supervisor")
    client.post(ack_url(alert))
    response = client.post(resolve_url(alert))
    assert response.status_code == 200
    alert.refresh_from_db()
    assert alert.status == Alert.Status.RESOLVED
    assert alert.resolved_by == user
    assert alert.resolved_at is not None


def test_cannot_resolve_twice(alert):
    client, _ = client_for("supervisor")
    client.post(ack_url(alert))
    client.post(resolve_url(alert))
    assert client.post(resolve_url(alert)).status_code == 409


def test_unknown_alert_gives_404(db):
    client, _ = client_for("supervisor")
    assert client.post(f"/api/alerts/{uuid.uuid4()}/acknowledge/").status_code == 404


def test_acknowledging_requires_login(alert):
    assert APIClient().post(ack_url(alert)).status_code == 401