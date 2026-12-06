import os

from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from alerts.models import AlertRule
from monitoring.models import MineZone, Sensor

DEMO_SENSORS = [
    ("Level 2 Section 4", "CO-001", Sensor.SensorType.CARBON_MONOXIDE),
    ("Level 2 Section 4", "O2-001", Sensor.SensorType.OXYGEN),
    ("Level 3 Section 1", "CO-002", Sensor.SensorType.CARBON_MONOXIDE),
    ("Level 3 Section 1", "O2-002", Sensor.SensorType.OXYGEN),
]

# Demo limits only. Real limits must come from a mine's own procedures and regulations.
DEMO_RULES = [
    {"sensor_type": "co", "direction": "above",
     "warning_level": 30, "danger_level": 60, "evacuate_level": 100},
    {"sensor_type": "o2", "direction": "below",
     "warning_level": 19.5, "danger_level": 18.0, "evacuate_level": 16.0},
]


class Command(BaseCommand):
    help = "Create demo zones, sensors, alert rules and a simulator user (safe to run repeatedly)."

    def handle(self, *args, **options):
        username = os.environ.get("SIM_USERNAME")
        password = os.environ.get("SIM_PASSWORD")
        if not username or not password:
            raise CommandError("Set SIM_USERNAME and SIM_PASSWORD in your .env file first.")

        for zone_name, serial, sensor_type in DEMO_SENSORS:
            zone, _ = MineZone.objects.get_or_create(name=zone_name)
            Sensor.objects.get_or_create(
                serial_number=serial, defaults={"zone": zone, "sensor_type": sensor_type}
            )

        for rule in DEMO_RULES:
            AlertRule.objects.get_or_create(
                zone=None, sensor_type=rule["sensor_type"], defaults=rule
            )

        user, created = User.objects.get_or_create(
            username=username, defaults={"role": User.Role.OPERATOR}
        )
        user.set_password(password)
        user.save()

        self.stdout.write(self.style.SUCCESS(
            f"Demo data ready. Simulator user '{username}' {'created' if created else 'updated'}."
        ))