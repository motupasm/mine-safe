"""Fake sensor simulator: logs in to the API and posts readings on a loop.

Examples:
    python simulator/simulate.py
    python simulator/simulate.py --spike CO-001=75
    python simulator/simulate.py --count 20 --interval 1
"""
import argparse
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

BASE_URL = os.environ.get("SIM_API_URL", "http://127.0.0.1:8000")

# serial: unit, normal level, normal random wobble
SENSORS = {
    "CO-001": {"unit": "ppm", "baseline": 4.0, "noise": 1.0},
    "O2-001": {"unit": "%", "baseline": 20.9, "noise": 0.1},
    "CO-002": {"unit": "ppm", "baseline": 3.0, "noise": 1.0},
    "O2-002": {"unit": "%", "baseline": 20.8, "noise": 0.1},
}


def parse_args():
    parser = argparse.ArgumentParser(description="Mine sensor simulator")
    parser.add_argument("--interval", type=float, default=2.0, help="seconds between rounds")
    parser.add_argument("--count", type=int, default=0, help="stop after N rounds (0 = run forever)")
    parser.add_argument("--spike", action="append", default=[], metavar="SERIAL=VALUE",
                        help="make a sensor report around VALUE, e.g. CO-001=75")
    parser.add_argument("--spike-after", type=int, default=3, help="round when spikes start")
    return parser.parse_args()


def parse_spikes(items):
    spikes = {}
    for item in items:
        serial, _, value = item.partition("=")
        if serial not in SENSORS:
            sys.exit(f"Unknown sensor in --spike: {serial}")
        try:
            spikes[serial] = float(value)
        except ValueError:
            sys.exit(f"Bad value in --spike: {item}")
    return spikes

def login(session, username, password):
    response = session.post(
        f"{BASE_URL}/api/token/", json={"username": username, "password": password}, timeout=5
    )
    response.raise_for_status()
    return response.json()["access"]


def make_value(serial, config, round_no, spikes, spike_after):
    centre = config["baseline"]
    if serial in spikes and round_no >= spike_after:
        centre = spikes[serial]
    return round(random.gauss(centre, config["noise"]), 2)

def main():
    args = parse_args()
    spikes = parse_spikes(args.spike)

    username = os.environ.get("SIM_USERNAME")
    password = os.environ.get("SIM_PASSWORD")
    if not username or not password:
        sys.exit("Set SIM_USERNAME and SIM_PASSWORD in your .env file.")

    session = requests.Session()
    try:
        token = login(session, username, password)
    except requests.RequestException as error:
        sys.exit(f"Could not log in at {BASE_URL}: {error}")

    round_no = 0
    while args.count == 0 or round_no < args.count:
        round_no += 1
        for serial, config in SENSORS.items():
            body = {
                "sensor_serial": serial,
                "value": make_value(serial, config, round_no, spikes, args.spike_after),
                "unit": config["unit"],
                "recorded_at": datetime.now(timezone.utc).isoformat(),
            }
            try:
                response = session.post(
                    f"{BASE_URL}/api/readings/", json=body,
                    headers={"Authorization": f"Bearer {token}"}, timeout=5,
                )
                if response.status_code == 401:  # access token expired: log in again and retry once
                    token = login(session, username, password)
                    response = session.post(
                        f"{BASE_URL}/api/readings/", json=body,
                        headers={"Authorization": f"Bearer {token}"}, timeout=5,
                    )
            except requests.RequestException as error:
                print(f"{serial}: request failed ({error}), will keep trying")
                continue

            line = f"{serial} {body['value']} {body['unit']} -> {response.status_code}"
            if response.status_code == 201 and response.json().get("alert"):
                line += f"  ALERT {response.json()['alert']['severity'].upper()}"
            elif response.status_code != 201:
                line += f"  {response.text[:120]}"
            print(line)
        time.sleep(args.interval)
        
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nSimulator stopped.")