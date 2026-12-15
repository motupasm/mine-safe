from .models import Alert, AlertRule
from monitoring.models import Sensor
from django.db import transaction
from django.utils import timezone


SEVERITY_RANK = {
    Alert.Severity.WARNING: 1,
    Alert.Severity.DANGER: 2,
    Alert.Severity.EVACUATE: 3,
}

# An alert is "ongoing" until someone resolves it. Acknowledging it does not end the danger.
ONGOING = [Alert.Status.OPEN, Alert.Status.ACKNOWLEDGED]


def find_rule(sensor):
    """A zone-specific rule wins over a mine-wide one."""
    return (
        AlertRule.objects.filter(sensor_type=sensor.sensor_type, zone=sensor.zone).first()
        or AlertRule.objects.filter(sensor_type=sensor.sensor_type, zone__isnull=True).first()
    )


def severity_for(rule, value):
    """Return the highest severity the value reaches, or None if it is within limits."""
    if rule.direction == AlertRule.Direction.ABOVE:
        def reached(limit):
            return value >= limit
    else:
        def reached(limit):
            return value <= limit

    if reached(rule.evacuate_level):
        return Alert.Severity.EVACUATE
    if reached(rule.danger_level):
        return Alert.Severity.DANGER
    if reached(rule.warning_level):
        return Alert.Severity.WARNING
    return None


def evaluate_reading(reading):
    """
    Create one alert per ongoing sensor issue.
    Escalate an existing alert when a higher severity is reached.
    """
    rule = find_rule(reading.sensor)
    if rule is None:
        return None

    severity = severity_for(rule, reading.value)
    if severity is None:
        return None

    with transaction.atomic():
        Sensor.objects.select_for_update().get(pk=reading.sensor_id)

        existing_alert = (
            Alert.objects.select_for_update()
            .filter(
                reading__sensor_id=reading.sensor_id,
                status__in=ONGOING,
            )
            .order_by("triggered_at")
            .first()
        )

        if existing_alert:
            current_rank = SEVERITY_RANK[existing_alert.severity]
            new_rank = SEVERITY_RANK[severity]

            if new_rank > current_rank:
                existing_alert.severity = severity
                existing_alert.save(update_fields=["severity"])
                return existing_alert

            return None

        return Alert.objects.create(
            reading=reading,
            rule=rule,
            severity=severity,
        )

    """
    Create one alert per ongoing sensor issue.
    Escalate an existing alert when a higher severity is reached.
    """
    rule = find_rule(reading.sensor)
    if rule is None:
        return None

    severity = severity_for(rule, reading.value)
    if severity is None:
        return None

    with transaction.atomic():
        # Serialize alert evaluation for this sensor.
        Sensor.objects.select_for_update().get(pk=reading.sensor_id)

        existing_alert = (
            Alert.objects.select_for_update()
            .filter(
                reading__sensor_id=reading.sensor_id,
                status__in=ONGOING,
            )
            .order_by("triggered_at")
            .first()
        )

        if existing_alert:
            current_rank = SEVERITY_RANK[existing_alert.severity]
            new_rank = SEVERITY_RANK[severity]

            if new_rank > current_rank:
                existing_alert.severity = severity
                existing_alert.save(update_fields=["severity"])

            return existing_alert

        return Alert.objects.create(
            reading=reading,
            rule=rule,
            severity=severity,
        )


class InvalidTransition(Exception):
    """Raised when an alert is asked to move to a state it cannot move to."""


def acknowledge_alert(alert, user):
    """open -> acknowledged. Records who saw it and when."""
    if alert.status != Alert.Status.OPEN:
        raise InvalidTransition("Only an open alert can be acknowledged.")
    alert.status = Alert.Status.ACKNOWLEDGED
    alert.acknowledged_by = user
    alert.acknowledged_at = timezone.now()
    alert.save(update_fields=["status", "acknowledged_by", "acknowledged_at"])
    return alert


def resolve_alert(alert, user):
    """acknowledged -> resolved. Records who closed it and when."""
    if alert.status != Alert.Status.ACKNOWLEDGED:
        raise InvalidTransition("Only an acknowledged alert can be resolved.")
    alert.status = Alert.Status.RESOLVED
    alert.resolved_by = user
    alert.resolved_at = timezone.now()
    alert.save(update_fields=["status", "resolved_by", "resolved_at"])
    return alert
    