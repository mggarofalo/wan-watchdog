# health-endpoint Specification

## Purpose

Defines the HTTP server the local watchdog runs inside its container: the public `/healthz` endpoint that the external probe and the Cloudflare monitor call back, and the token-protected `/status` endpoint. The public endpoint reveals nothing about the network it protects.

## Requirements

### Requirement: Health server runs independently of probes
The health server SHALL listen on `WATCHDOG_BIND`:`WATCHDOG_PORT` (default `0.0.0.0:8080`) on its own thread, handle requests concurrently, and keep answering while a probe is waiting on a timeout or the watchdog is in its post-reboot grace. Access lines SHALL be logged only at debug level.

#### Scenario: Probe blocked on a timeout
- **WHEN** the outbound probe is waiting on a 20-second timeout
- **THEN** `GET /healthz` still answers at once

### Requirement: Instance ID per process
The watchdog SHALL generate a 16-character hexadecimal instance ID once at start-up and use it in every health reply. A restarted process SHALL have a new ID.

#### Scenario: Restart changes the ID
- **WHEN** the container restarts
- **THEN** `/healthz` returns a different `instance` value

### Requirement: Health reply
`GET` of `/`, `/healthz` or `/health`, ignoring any query string and trailing slash, SHALL return HTTP 200 with the JSON object `{"status": "ok", "instance": <ID>, "ts": <Unix time in whole seconds>, "version": <application version>}`.

#### Scenario: Cache-busted request
- **WHEN** a client requests `/healthz/?_wd=0123456789ab`
- **THEN** the reply is HTTP 200 with `status` `ok`, this process's `instance`, the current `ts`, and the release's version string (for example `1.2.1`)

### Requirement: Replies are never cacheable
Every reply SHALL carry `Content-Type: application/json`, a `Content-Length`, `Cache-Control: no-store, no-cache, must-revalidate` and `Pragma: no-cache`. The `Server` header SHALL name `wan-watchdog` and SHALL NOT include the Python version.

#### Scenario: Cache headers
- **WHEN** a client fetches `/healthz`
- **THEN** the `Cache-Control` header contains `no-store`

### Requirement: Status endpoint is off without a token
When `WATCHDOG_STATUS_TOKEN` is empty, `GET /status` SHALL return HTTP 404 with `{"error": "not found"}`, the same as any unknown path.

#### Scenario: Default deployment
- **WHEN** no status token is configured and a client requests `/status`
- **THEN** the reply is HTTP 404 `{"error": "not found"}`

### Requirement: Status endpoint authentication
When a token is configured, `/status` SHALL accept it from the `token` query parameter or the `X-Status-Token` header, comparing each in constant time. A request with neither matching SHALL get HTTP 403 with `{"error": "forbidden"}`.

#### Scenario: Wrong token
- **WHEN** a client requests `/status?token=wrong`
- **THEN** the reply is HTTP 403 `{"error": "forbidden"}`

#### Scenario: Header token
- **WHEN** a client sends `X-Status-Token` equal to `WATCHDOG_STATUS_TOKEN`
- **THEN** the reply is HTTP 200 with the status document

#### Scenario: Non-ASCII token
- **WHEN** a client requests `/status?token=%C3%A9` and the configured token is ASCII
- **THEN** the reply is HTTP 403 `{"error": "forbidden"}`, not a server error

### Requirement: Status document contents
An authorised `/status` reply SHALL be HTTP 200 with `status` `ok`, `instance`, `last_verdict`, `last_check_ts`, `consecutive_failures`, `reboot_count`, `last_reboot_ts`, `last_reboot_reason`, `history`, `dry_run`, `notification_incident` (the local incident ID or null), `pending_notifications` (the outbox length), `mesh` (the last mesh summary) and `mesh_incident` (the mesh incident ID or null). It SHALL NOT include the gateway access code or any token.

#### Scenario: No open incidents
- **WHEN** an authorised client requests `/status` while no incident is open
- **THEN** `notification_incident` and `mesh_incident` are null

### Requirement: Unknown paths and methods
Any other `GET` path SHALL return HTTP 404 with `{"error": "not found"}`. `HEAD` SHALL return the same status code and headers as `GET` for the same path, with no body.

#### Scenario: Unknown path
- **WHEN** a client requests `/metrics`
- **THEN** the reply is HTTP 404 `{"error": "not found"}`

#### Scenario: HEAD request
- **WHEN** a client sends `HEAD /healthz`
- **THEN** the status code and headers, including `Content-Length`, match a `GET /healthz`, and no body bytes are sent
