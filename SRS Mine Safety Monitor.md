# Software Requirements Specification: Mine Safety Monitor

Version 0.1 (draft) · 3 December 2026 · Author: Survive Motupa · Working title: Mine Safety Monitor

## 1. Introduction

### 1.1 Purpose

This document defines the requirements for a backend system that monitors gas and environmental conditions in underground mine zones, raises alerts when conditions become unsafe, and records how people responded. It guides design, development, and testing, and serves as portfolio documentation.

### 1.2 Scope

The system ingests readings from simulated sensors, stores them, evaluates them against configurable limits, and creates severity-graded alerts. Authorised users acknowledge and resolve alerts, file incident reports, and review an audit trail that is designed to reveal tampering.

The system does not control equipment, does not connect to real mine systems, and uses no real mine data. It is a learning and portfolio project and must not be used for real safety decisions.

### 1.3 Definitions

- **Zone:** a named area of the mine, such as a level or section.
- **Sensor:** a device (simulated) that measures one quantity in one zone, such as carbon monoxide.
- **Reading:** one measurement from a sensor at a point in time.
- **Alert rule:** a configurable set of limits for a sensor type, optionally for a specific zone.
- **Alert:** a record created when a reading crosses a limit, with a severity.
- **Incident:** a report of a safety event, written by a person.
- **User:** a person who logs in to the system.
- **Worker:** a person who works underground and is tracked by the system. A worker does not necessarily log in.
- **Audit log:** an append-only record of security-relevant actions.

### 1.4 References

South African Mine Health and Safety Act, the Protection of Personal Information Act (POPIA), OWASP Top 10, and the STRIDE threat-modelling method. Specific legal and regulatory details are to be researched and confirmed before they are cited as requirements.

## 2. Overall description

### 2.1 Product perspective

A standalone system made of four parts: a sensor simulator, an ingestion path (HTTP first, MQTT later), a Django REST backend with PostgreSQL, and an optional dashboard. It is not part of a larger system.

### 2.2 User classes

- **Operator:** submits and views readings and alerts for assigned zones.
- **Supervisor:** everything an operator can do, plus acknowledging and resolving alerts.
- **Safety officer:** reviews alerts, files and manages incidents, and reads audit logs.
- **Admin:** manages users, zones, sensors, and alert rules.

Workers are records, not user accounts, unless a worker is also given a login.

### 2.3 Operating environment

Python, Django, Django REST Framework, PostgreSQL, developed in WSL2 on Windows and deployed on Linux. Docker, Nginx, and an MQTT broker (Mosquitto) are added in later phases.

### 2.4 Constraints

- No physical hardware; all sensor data is simulated.
- Alert limits must be configurable and never hardcoded, because real limits vary by mine and gas.
- Built by one developer alongside university studies, so scope is delivered in phases.

### 2.5 Assumptions

- Real-world limits and procedures differ between mines and will be researched, not guessed.
- The system supports safety work and does not replace certified safety systems.

## 3. Functional requirements

### Phase 1: core API and alerting

- **FR-1 Authentication:** users log in and receive a JWT access token with an expiry and a refresh mechanism.
- **FR-2 Role-based access:** every endpoint enforces permissions by role; access outside a role is denied and logged.
- **FR-3 Zone management:** admins create, edit, and deactivate zones.
- **FR-4 Sensor management:** admins register sensors with a serial number, type, zone, and status.
- **FR-5 Reading ingestion:** an authenticated endpoint accepts sensor id, value, unit, and timestamp. It rejects unknown or inactive sensors, malformed values, and implausible timestamps.
- **FR-6 Reading queries:** authorised users retrieve readings by sensor, zone, and time range, with pagination.
- **FR-7 Alert rules:** admins define warning, danger, and evacuate limits per sensor type, optionally per zone.
- **FR-8 Alert generation:** each accepted reading is evaluated against the matching rule, and an alert with a severity is created, linked to the reading that triggered it.
- **FR-9 Alert handling:** supervisors acknowledge and resolve alerts; the system records who acted and when.

### Phase 2: streaming ingestion

- **FR-10 MQTT ingestion:** a consumer service receives readings from an MQTT broker and stores them using the same validation as FR-5.
- **FR-11 Silent sensor detection:** the system records when each sensor was last seen and raises an alert when a sensor stops reporting.

### Phase 3: detection

- **FR-12 Anomaly detection:** readings are compared with a rolling average, and unusual deviations (z-score) raise an alert even when fixed limits are not crossed.
- **FR-13 Data quality:** duplicate and out-of-order readings are handled without corrupting data or creating duplicate alerts.

### Phase 4: incidents, workers, and audit

- **FR-14 Incident management:** safety officers create incidents linked to a zone, to related alerts, and to involved workers.
- **FR-15 Worker records:** workers are stored with an employee number, name, and department, and can be linked to incidents.
- **FR-16 Audit logging:** logins, permission denials, alert actions, configuration changes, and incident changes are recorded, and each entry includes a hash of the previous entry.
- **FR-17 Audit verification:** a function verifies the audit chain and reports any entry that has been altered or removed.

### Later phases (optional)

- **FR-18 Zone presence:** record which workers are in which zone, so an evacuation alert can list who is affected.
- **FR-19 Dashboard:** a live view of zone status and open alerts.
- **FR-20 Industrial protocol simulator:** an OPC UA or Modbus simulator for the OT security exercise.

## 4. Non-functional requirements

### 4.1 Security

- Passwords are stored only as strong hashes.
- Secrets and credentials come from environment variables and are never committed.
- All input is validated; API responses do not leak internal details.
- Rate limiting applies to login and ingestion endpoints.
- Least privilege applies to roles and to the database user.
- HTTPS is used in deployment.
- Dependencies are scanned for known vulnerabilities, and code is scanned for common issues.
- Sensitive data does not appear in logs.
- A written threat model (STRIDE) accompanies the system.

### 4.2 Auditability

Security-relevant actions are logged with user, action, affected object, timestamp, and source address. The audit log is append-only at the application level, and tampering is detectable by chain verification.

### 4.3 Privacy

Worker data is personal information. It is collected only where needed, visible only to roles that require it, and every access to it is logged, in line with POPIA principles.

### 4.4 Reliability

Restarting a service must not silently lose readings. Ingestion is idempotent where practical. A failed alert evaluation is recorded and does not block ingestion.

### 4.5 Performance (initial targets, to be validated by testing)

- Ingest about 50 readings per second on a development laptop.
- Create an alert within 2 seconds of the triggering reading arriving.
- Reading queries by sensor and time range use an index on sensor and recorded time.

### 4.6 Maintainability

Automated tests (pytest) cover core rules, permissions, and alert logic. Database changes go through migrations. A CI pipeline runs tests on every push.

## 5. External interfaces

- **REST API:** JSON over HTTP(S), JWT bearer authentication, versioned under /api/.
- **MQTT (Phase 2):** a topic per sensor or zone, with delivery guarantees chosen to avoid silent loss.
- **Database:** PostgreSQL accessed through the Django ORM.
- **Simulator:** a Python program that generates normal readings and can trigger scenarios such as a gas spike, a silent sensor, duplicate data, and hostile input.

## 6. Data requirements

Core entities: User, Worker, MineZone, Sensor, SensorReading, AlertRule, Alert, Incident, IncidentWorker, AuditLog. Later: ZoneEntry.

Key relationships:

- A zone has many sensors; a sensor has many readings.
- An alert refers to the reading that triggered it and to the user who acknowledged and resolved it.
- An incident refers to a zone, to related alerts, and to involved workers.
- Each audit entry refers to the user and the affected object, and stores the previous entry hash and its own hash.

## 7. Out of scope

Real hardware integration, real mine data, controlling ventilation or equipment, regulatory certification, and a mobile app.

## 8. Phase 1 acceptance criteria

- A user can log in, and endpoints enforce role permissions.
- An admin can create zones, sensors, and alert rules.
- A simulated reading is ingested through the API, stored, and evaluated.
- A reading above a limit creates an alert with the correct severity, and a supervisor can acknowledge and resolve it.
- Automated tests cover ingestion, alert generation, and permission checks.

## 9. Open questions

- Should role be a simple choice field or its own table?
- Which gases and limits will the simulator use as realistic defaults, and where will they be sourced?
- Will the dashboard be built, and with what?
