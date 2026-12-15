from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from alerts.models import Alert, AlertRule
from monitoring.models import MineZone, Sensor, SensorReading

URL = "/api/readings/"


def client_for(role):
    user = User.objects.create_user(username=f"{role}-user", password="test-pass-123", role=role)
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def payload(**overrides):
    data = {
        "sensor_serial": "CO-001",
        "value": 5.0,
        "unit": "ppm",
        "recorded_at": timezone.now().isoformat(),
    }
    data.update(overrides)
    return data


@pytest.fixture
def zone(db):
    return MineZone.objects.create(name="Level 2 Section 4")


@pytest.fixture
def co_sensor(zone):
    return Sensor.objects.create(
        zone=zone, serial_number="CO-001", sensor_type=Sensor.SensorType.CARBON_MONOXIDE
    )


@pytest.fixture
def co_rule(db):
    # Example numbers for testing only, not real safety limits.
    return AlertRule.objects.create(
        sensor_type="co", direction="above", warning_level=30, danger_level=60, evacuate_level=100
    )


def test_login_returns_tokens(db):
    User.objects.create_user(username="sam", password="test-pass-123", role="operator")
    response = APIClient().post("/api/token/", {"username": "sam", "password": "test-pass-123"})
    assert response.status_code == 200
    assert "access" in response.data and "refresh" in response.data


def test_wrong_password_is_rejected(db):
    User.objects.create_user(username="sam", password="test-pass-123", role="operator")
    response = APIClient().post("/api/token/", {"username": "sam", "password": "wrong"})
    assert response.status_code == 401


def test_ingest_requires_authentication(co_sensor):
    response = APIClient().post(URL, payload(), format="json")
    assert response.status_code == 401


def test_safety_officer_cannot_ingest(co_sensor):
    response = client_for("safety_officer").post(URL, payload(), format="json")
    assert response.status_code == 403


def test_normal_reading_is_stored_without_alert(co_sensor, co_rule):
    response = client_for("operator").post(URL, payload(value=5), format="json")
    assert response.status_code == 201 , response.data
    assert response.data["alert"] is None
    assert SensorReading.objects.count() == 1
    assert Alert.objects.count() == 0


def test_ingest_updates_last_seen(co_sensor):
    assert co_sensor.last_seen_at is None
    client_for("operator").post(URL, payload(), format="json")
    co_sensor.refresh_from_db()
    assert co_sensor.last_seen_at is not None


@pytest.mark.parametrize(
    "value, expected",
    [(30, "warning"), (65, "danger"), (100, "evacuate"), (250, "evacuate")],
)
def test_high_reading_creates_alert_with_right_severity(co_sensor, co_rule, value, expected):
    response = client_for("operator").post(URL, payload(value=value), format="json")
    assert response.status_code == 201
    assert response.data["alert"]["severity"] == expected
    alert = Alert.objects.get()
    assert alert.status == Alert.Status.OPEN
    assert alert.reading.value == value


def test_low_oxygen_triggers_below_rule(zone):
    Sensor.objects.create(zone=zone, serial_number="O2-001", sensor_type="o2")
    AlertRule.objects.create(
        sensor_type="o2", direction="below", warning_level=19.5, danger_level=18, evacuate_level=16
    )
    client = client_for("operator")
    ok = client.post(URL, payload(sensor_serial="O2-001", value=20.9, unit="%"), format="json")
    low = client.post(URL, payload(sensor_serial="O2-001", value=17.5, unit="%"), format="json")
    assert ok.data["alert"] is None
    assert low.data["alert"]["severity"] == "danger"


def test_zone_rule_overrides_mine_wide_rule(zone, co_sensor, co_rule):
    AlertRule.objects.create(
        zone=zone, sensor_type="co", direction="above",
        warning_level=10, danger_level=20, evacuate_level=40,
    )
    response = client_for("operator").post(URL, payload(value=25), format="json")
    assert response.data["alert"]["severity"] == "danger"


def test_unknown_sensor_is_rejected(co_sensor):
    response = client_for("operator").post(URL, payload(sensor_serial="NOPE"), format="json")
    assert response.status_code == 400
    assert SensorReading.objects.count() == 0


def test_inactive_sensor_is_rejected(co_sensor):
    co_sensor.status = Sensor.Status.INACTIVE
    co_sensor.save()
    response = client_for("operator").post(URL, payload(), format="json")
    assert response.status_code == 400


def test_future_timestamp_is_rejected(co_sensor):
    future = (timezone.now() + timedelta(hours=1)).isoformat()
    response = client_for("operator").post(URL, payload(recorded_at=future), format="json")
    assert response.status_code == 400


@pytest.mark.parametrize("bad_value", ["nan", "inf", "-inf", "abc", None])
def test_bad_values_are_rejected(co_sensor, bad_value):
    response = client_for("operator").post(URL, payload(value=bad_value), format="json")
    assert response.status_code == 400
    assert SensorReading.objects.count() == 0
    
# --- Alert de-duplication: one ongoing problem should be one alert ---

def post_value(client, value, **overrides):
    return client.post(URL, payload(value=value, **overrides), format="json")


def test_repeated_breach_does_not_create_new_alert(co_sensor, co_rule):
    client = client_for("operator")
    first = post_value(client, 65)
    second = post_value(client, 66)
    assert first.data["alert"] is not None
    assert second.data["alert"] is None
    assert SensorReading.objects.count() == 2  # the data is still recorded
    assert Alert.objects.count() == 1


def test_worse_reading_escalates_existing_alert(co_sensor, co_rule):
    client = client_for("operator")

    first = post_value(client, 65)
    original_alert_id = first.data["alert"]["id"]

    response = post_value(client, 120)

    assert response.data["alert"]["severity"] == "evacuate"
    assert response.data["alert"]["id"] == original_alert_id
    assert Alert.objects.count() == 1

    alert = Alert.objects.get()
    assert alert.severity == Alert.Severity.EVACUATE


def test_less_severe_reading_after_worse_one_creates_no_alert(co_sensor, co_rule):
    client = client_for("operator")
    post_value(client, 120)
    response = post_value(client, 65)
    assert response.data["alert"] is None
    assert Alert.objects.count() == 1


def test_acknowledged_alert_still_counts_as_ongoing(co_sensor, co_rule):
    client = client_for("operator")
    post_value(client, 65)
    alert = Alert.objects.get()
    alert.status = Alert.Status.ACKNOWLEDGED
    alert.save()
    assert post_value(client, 66).data["alert"] is None


def test_resolved_alert_allows_a_new_alert(co_sensor, co_rule):
    client = client_for("operator")
    post_value(client, 65)
    alert = Alert.objects.get()
    alert.status = Alert.Status.RESOLVED
    alert.save()
    response = post_value(client, 66)
    assert response.data["alert"] is not None
    assert Alert.objects.count() == 2


def test_alerts_are_tracked_per_sensor(zone, co_sensor, co_rule):
    Sensor.objects.create(zone=zone, serial_number="CO-002", sensor_type="co")
    client = client_for("operator")
    post_value(client, 65)
    other = post_value(client, 65, sensor_serial="CO-002")
    assert other.data["alert"] is not None
    
    
# --- Physically impossible values ---

@pytest.mark.parametrize("bad_value", [-1, 100.5, 250])
def test_impossible_oxygen_is_rejected(zone, bad_value):
    Sensor.objects.create(zone=zone, serial_number="O2-001", sensor_type="o2")
    response = client_for("operator").post(
        URL, payload(sensor_serial="O2-001", value=bad_value, unit="%"), format="json"
    )
    assert response.status_code == 400
    assert "value" in response.data
    assert SensorReading.objects.count() == 0


@pytest.mark.parametrize("edge_value", [0, 100])
def test_oxygen_at_the_limits_is_accepted(zone, edge_value):
    Sensor.objects.create(zone=zone, serial_number="O2-001", sensor_type="o2")
    response = client_for("operator").post(
        URL, payload(sensor_serial="O2-001", value=edge_value, unit="%"), format="json"
    )
    assert response.status_code == 201


def test_negative_gas_reading_is_rejected(co_sensor):
    response = client_for("operator").post(URL, payload(value=-5), format="json")
    assert response.status_code == 400
    assert "value" in response.data


def test_zero_gas_reading_is_accepted(co_sensor):
    assert client_for("operator").post(URL, payload(value=0), format="json").status_code == 201
    
# --- Reading history for one sensor ---

def history_url(serial="CO-001"):
    return f"/api/sensors/{serial}/readings/"


def make_reading(sensor, value, hours_ago):
    return SensorReading.objects.create(
        sensor=sensor, value=value, unit="ppm",
        recorded_at=timezone.now() - timedelta(hours=hours_ago),
    )


def test_history_requires_login(co_sensor):
    assert APIClient().get(history_url()).status_code == 401


def test_any_role_can_read_history_newest_first(co_sensor):
    make_reading(co_sensor, 1, hours_ago=3)
    make_reading(co_sensor, 2, hours_ago=1)
    make_reading(co_sensor, 3, hours_ago=2)
    response = client_for("operator").get(history_url())
    assert response.status_code == 200
    assert [r["value"] for r in response.data["results"]] == [2, 3, 1]


def test_history_defaults_to_the_last_24_hours(co_sensor):
    make_reading(co_sensor, 1, hours_ago=2)
    make_reading(co_sensor, 2, hours_ago=30)
    response = client_for("operator").get(history_url())
    assert [r["value"] for r in response.data["results"]] == [1]


def test_history_respects_start_and_end(co_sensor):
    make_reading(co_sensor, 1, hours_ago=10)
    make_reading(co_sensor, 2, hours_ago=5)
    make_reading(co_sensor, 3, hours_ago=1)
    start = (timezone.now() - timedelta(hours=6)).isoformat()
    end = (timezone.now() - timedelta(hours=2)).isoformat()
    response = client_for("operator").get(history_url(), {"start": start, "end": end})
    assert [r["value"] for r in response.data["results"]] == [2]


def test_history_only_shows_the_requested_sensor(zone, co_sensor):
    other = Sensor.objects.create(zone=zone, serial_number="CO-002", sensor_type="co")
    make_reading(co_sensor, 1, hours_ago=1)
    make_reading(other, 99, hours_ago=1)
    response = client_for("operator").get(history_url("CO-001"))
    assert [r["value"] for r in response.data["results"]] == [1]


def test_history_for_unknown_sensor_is_404(db):
    assert client_for("operator").get(history_url("NOPE")).status_code == 404


def test_history_rejects_bad_dates(co_sensor):
    response = client_for("operator").get(history_url(), {"start": "yesterday-ish"})
    assert response.status_code == 400


def test_history_rejects_start_after_end(co_sensor):
    now = timezone.now()
    params = {"start": now.isoformat(), "end": (now - timedelta(hours=1)).isoformat()}
    assert client_for("operator").get(history_url(), params).status_code == 400