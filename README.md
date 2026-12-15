# Mine Safety Monitor

A backend system that watches gas sensors in underground mine zones, raises an alert when a reading becomes unsafe, and keeps a record of who responded.

Built with Django, Django REST Framework and PostgreSQL. It uses simulated sensors, so no hardware is needed.

> **Learning and portfolio project.** The alert limits in the demo data are example numbers, not real safety limits. It must not be used to make real safety decisions.

## The problem, in plain words

Underground, the air can become dangerous. Carbon monoxide can build up, and oxygen can run low. Mines put sensors in the tunnels, but someone has to be told quickly when a reading turns unsafe, and there has to be a trustworthy record of who dealt with it.

Think of the smoke alarms in a large building, all reporting to one control room. This project is the control room's brain. It listens to every sensor, decides which readings are serious, and makes sure a person confirms each alert.

## What it does

- Accepts readings from sensors over an authenticated API and validates every one.
- Compares each reading with configurable limits and raises an alert at the right severity: **warning**, **danger** or **evacuate**.
- Creates **one alert per ongoing problem**, so a single gas leak does not bury a supervisor in duplicates. Every reading is still stored.
- Lets supervisors **acknowledge** an alert ("I'm responding") and then **resolve** it ("the danger is over"), recording who did each and when.
- Keeps the full reading history for each sensor, searchable by time range.

## How it works

```
Sensor simulator ──► POST /api/readings/ ──► validation ──► store reading ──► check limits ──► alert
                      (JWT login, role check)                                                    │
Supervisors ◄── GET /api/alerts/ ◄──────────────────────────────────────────────────────────────┘
            ──► acknowledge ──► resolve
```

A diagram of the architecture and a database diagram are in the [docs folder](docs/).

## Security

- **Authentication:** JWT login with 15-minute access tokens and a refresh token.
- **Authorization:** four roles (operator, supervisor, safety officer, admin). Every endpoint is locked by default, and roles are checked on the server for each request.
- **Input validation:** unknown or inactive sensors, `NaN` and infinite values, timestamps in the future, and physically impossible values (for example, 120% oxygen) are all rejected.
- **Secrets** come from environment variables and are never committed.
- **Database constraints** back up the code. Alert limits must be in a valid order, and records that history depends on cannot be deleted.
- **Race conditions:** acknowledging and resolving lock the alert row, so two supervisors acting at the same moment cannot overwrite each other.
- **Alert IDs are UUIDs**, so they cannot be guessed from the URL.

Planned security improvements: tamper-evident audit logging, API rate limiting, and a documented threat model. The deployed API is served over HTTPS.

## Live Demo

The API is deployed on Render, with PostgreSQL hosted on Neon.

- **API Base URL:** https://mine-safe.onrender.com/
- **Swagger UI:** https://mine-safe.onrender.com/api/docs/
- **ReDoc:** https://mine-safe.onrender.com/api/redoc/

Authentication is required for protected endpoints. Use the demo setup instructions to understand how to configure sensors, zones, and alert rules.

## API

| Method | Endpoint | Who | Purpose |
|---|---|---|---|
| POST | `/api/token/` | anyone | Log in, receive access and refresh tokens |
| POST | `/api/token/refresh/` | anyone with a refresh token | Get a new access token |
| POST | `/api/readings/` | operator, supervisor, admin | Submit a sensor reading |
| GET | `/api/sensors/{serial}/readings/?start=&end=` | any role | Reading history (default: last 24 hours) |
| GET | `/api/alerts/?status=&severity=` | any role | List alerts, newest first |
| POST | `/api/alerts/{id}/acknowledge/` | supervisor, safety officer, admin | Open → acknowledged |
| POST | `/api/alerts/{id}/resolve/` | supervisor, safety officer, admin | Acknowledged → resolved |

An invalid state change, such as resolving an alert that was never acknowledged, returns `409 Conflict`. Zones, sensors and alert rules are managed in the Django admin.

## Run it locally

You need Python 3.13+ and PostgreSQL.

**1. Get the code and install packages**
```
git clone https://github.com/motupasm/mine-safe.git
cd mine-safe
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**2. Create the database** (in `psql`, as the `postgres` user)
```sql
CREATE USER mine_user WITH PASSWORD 'choose-a-password';
CREATE DATABASE mine_safe OWNER mine_user;
ALTER USER mine_user CREATEDB;
```
`CREATEDB` lets the test runner build a temporary database.

**3. Configure.** Copy `.env.example` to `.env` and fill in your own values. Generate a secret key with:
```
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

**4. Set up and start**
```
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo
python manage.py runserver
```
`seed_demo` creates example zones, sensors, alert rules and a simulator user. It is safe to run more than once.

**5. Watch it work.** In a second terminal:
```
python simulator/simulate.py --spike CO-001=75
```
```
CO-002 3.69 ppm -> 201
CO-001 73.33 ppm -> 201  ALERT DANGER
CO-001 76.66 ppm -> 201
CO-001 74.96 ppm -> 201
```
`CO-001` starts reporting dangerous levels. One alert is created, and every reading is stored. Open `http://127.0.0.1:8000/admin/` to see them, or use the API above.

## Tests

```
pytest
```
53 tests cover login, role permissions, input validation, alert generation and de-duplication, the alert life cycle, and reading history.

## Design decisions

- **One alert per ongoing problem.** An alert counts as ongoing while it is open or acknowledged. Repeated readings do not create duplicate alerts. When a worse reading occurs, the existing alert is escalated (warning → danger → evacuate) while retaining its original ID. Once an alert is resolved, a later unsafe reading can create a new alert. Acknowledging an alert does not mean the danger is over.
- **Plausible is not the same as safe.** A reading is rejected only if it is physically impossible. A deadly concentration is still a real reading, and it must raise an alert and never be discarded.
- **Limits are data, not code.** Alert rules live in the database, can differ by zone, and handle "unsafe when high" (carbon monoxide) and "unsafe when low" (oxygen).
- **The alert logic is separate from the web layer** (`alerts/services.py`), so a future message-queue consumer can reuse it unchanged.

## Roadmap

## Roadmap

- [x] Authenticated, validated sensor ingestion with role-based access
- [x] Alert generation with warning, danger, and evacuate severity levels
- [x] Alert deduplication and severity escalation
- [x] Alert acknowledgment and resolution lifecycle
- [x] Sensor simulator and demo data
- [x] Production deployment with PostgreSQL and HTTPS
- [ ] Streaming ingestion over MQTT and detection of sensors that go silent
- [ ] Anomaly detection using rolling averages and z-scores
- [ ] Incidents, worker records, and a tamper-evident audit log
- [ ] API rate limiting, Docker, and a documented threat model

## Documentation

- [Software requirements specification](docs/SRS%20Mine%20Safety%20Monitor.md)
- [Architecture diagram](docs/mine-safety-monitor-architecture.drawio.svg)
- [Database diagram](docs/mine-safety-monitor-erd.drawio.svg)

## About

Built by Survive Motupa, a BSc Computer Science student at the University of Venda, as a backend and security engineering portfolio project.
