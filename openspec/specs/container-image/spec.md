# container-image Specification

## Purpose

Defines the Docker image that runs the local watchdog and the Compose template the owner copies to deploy it: the runtime user, ports, data volume, Docker health check and the safe starting values in the template.

## Requirements

### Requirement: Image runtime
The image SHALL be built on `python:3.12-alpine` with `tzdata`, run as the unprivileged user `watchdog` (UID 10001), and start `python3 /app/watchdog.py` with any container arguments passed through. It SHALL set `WATCHDOG_PORT=8080`, `WATCHDOG_STATE_FILE=/data/state.json` and unbuffered Python output, declare `/data` as a volume owned by `watchdog`, and expose `8080/tcp` and `5514/udp`.

#### Scenario: Arguments pass through
- **WHEN** the owner runs the image with `--test`
- **THEN** the watchdog starts in test mode

#### Scenario: Time zone applies to logs
- **WHEN** the container runs with `TZ` set to `America/New_York`
- **THEN** log timestamps use that zone

### Requirement: Image contents
The image SHALL contain `watchdog.py`, `bgw320.py`, `health.py`, `notifier.py`, `mesh.py`, `selftest.py`, `test_notifier.py`, `test_mesh.py` and `testdata/`, so the offline self-test can run inside it. It SHALL NOT contain the `.github` release tooling, `cloud-monitor/`, `nginx/` or the Compose file.

#### Scenario: Self-test in the container
- **WHEN** the owner runs `python3 /app/selftest.py --offline` inside the container
- **THEN** the suite runs, and the release-policy test is skipped because the release tooling is not in the image

### Requirement: Docker health check
The image SHALL tell Docker it is healthy when `GET http://127.0.0.1:$WATCHDOG_PORT/healthz` returns HTTP 200 within 4 seconds, checking every 30 seconds with a 5-second timeout, a 20-second start period and 3 retries. It SHALL reflect only whether the health server answers, not the network verdict.

#### Scenario: WAN outage
- **WHEN** the watchdog's verdict is `wan_down` and its health server is running
- **THEN** Docker reports the container healthy

### Requirement: Compose template starts safe
The tracked `docker-compose.yml` SHALL use image `ghcr.io/mggarofalo/wan-watchdog:stable`, restart `unless-stopped`, publish host port `3000` to container port `8080` and UDP `514` to `5514`, mount `./data` at `/data`, and limit JSON logs to 3 files of 10 MB. It SHALL set `WATCHDOG_DRY_RUN` `"true"`, `WATCHDOG_SCHEDULED_REBOOT_DAYS` `0` and `MESH_SYSLOG_PORT` `5514`.

#### Scenario: First deployment
- **WHEN** the owner fills in the template and starts it unchanged otherwise
- **THEN** the watchdog logs reboot decisions without sending them, and no scheduled reboot runs

### Requirement: Template placeholders
Every value the owner must supply SHALL be a literal `CHANGE_ME` placeholder in the template, with no `.env` file or shell interpolation: `BGW_GATEWAY_HOST`, `BGW_ACCESS_CODE`, `WATCHDOG_EXTERNAL_URL`, `WATCHDOG_PROXY_URL` and `WATCHDOG_PROXY_HOST`. Secrets in the template (`BGW_ACCESS_CODE`, `MESH_ROUTER_PASSWORD`, `WATCHDOG_NOTIFY_TOKEN`, `WATCHDOG_STATUS_TOKEN`) SHALL be placeholders or empty.

#### Scenario: Unedited template
- **WHEN** the owner starts the template without replacing the placeholders
- **THEN** the external URL points at `health.CHANGE_ME.com` and the access code is `CHANGE_ME`, so no real gateway or domain is contacted by accident
