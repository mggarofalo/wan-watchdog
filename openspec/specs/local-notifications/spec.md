# local-notifications Specification

## Purpose

Defines how the local watchdog sends ntfy-style notifications: incidents per scope, one message per event per incident, recovery after three healthy checks, one-off notices, and a persistent, ordered outbox with retries that survives container restarts. Covers both the `local` scope (gateway diagnosis) and the `mesh` scope (router mesh monitor); which events each sends is in `gateway-reboot-policy` and `router-mesh-monitor`.

## Requirements

### Requirement: Notifications need a URL
When `WATCHDOG_NOTIFY_URL` is empty, the watchdog SHALL NOT open incidents, queue messages or send anything. Messages already in the outbox SHALL stay there and SHALL be sent if a URL is configured again.

#### Scenario: Notifications off
- **WHEN** `WATCHDOG_NOTIFY_URL` is empty and a `cooldown` event occurs
- **THEN** no incident is opened and no request is made

### Requirement: Two independent scopes
The watchdog SHALL keep two scopes, each with its own incident and healthy streak: `local`, with title `wan-watchdog local diagnostics` and message prefix `[wan-watchdog local]`, and `mesh`, with title `Router mesh` and prefix `[router mesh]`. Both scopes SHALL share one outbox.

#### Scenario: Healthy WAN does not close a router incident
- **WHEN** a mesh incident is open and the gateway checks are healthy for 10 cycles
- **THEN** the mesh incident stays open and no mesh `recovered` message is queued

### Requirement: One message per event per incident
Queuing an event SHALL open an incident in its scope when none is open (a 12-character hex ID and a start time) and reset that scope's healthy streak. An event key already sent in the open incident SHALL be ignored. A new event SHALL be queued with ID `<incident>:<event>` and message `<prefix> <message>` followed by a line `Incident <incident>; observed <UTC time, ISO 8601, seconds>`.

#### Scenario: Long outage
- **WHEN** the `cooldown` event is queued every minute for 4.5 hours, across a container restart
- **THEN** exactly one `cooldown` message is sent and the incident ID stays the same

#### Scenario: Different events in one incident
- **WHEN** `diagnosis:proxy_down` and then `cooldown` are queued in one incident
- **THEN** both messages are queued

### Requirement: Recovery after three healthy checks
Each healthy check SHALL add 1 to its scope's streak, up to 3; each unhealthy check SHALL reset it to 0. When the streak reaches 3 with an incident open, the watchdog SHALL queue `recovered` with `Recovery confirmed by 3 healthy checks, <N> min after the first <scope> event.` and close the incident.

#### Scenario: Brief recovery
- **WHEN** an incident is open and checks go healthy, healthy, unhealthy
- **THEN** the incident stays open and no `recovered` message is queued

#### Scenario: Confirmed recovery rearms events
- **WHEN** three healthy checks close an incident and the `cooldown` event happens again later
- **THEN** a new incident opens and a new `cooldown` message is sent

#### Scenario: Healthy checks without an incident
- **WHEN** no incident is open and checks are healthy
- **THEN** nothing is queued

### Requirement: One-off notices
A notice SHALL be queued outside any incident, with ID `notice-<12 hex>:<event>` and message `<prefix> <message>` followed by `Observed <UTC time>`. Notices SHALL NOT be deduplicated and SHALL NOT open or close an incident.

#### Scenario: Router restart notice
- **WHEN** the mesh monitor reports `router_rebooted`
- **THEN** a notice is queued and no mesh incident is opened

### Requirement: State is saved before sending
Every queued message SHALL be saved to the state file before any send. When the state file cannot be saved, the watchdog SHALL send nothing in that flush.

#### Scenario: Disk full
- **WHEN** saving the state fails at the start of a flush
- **THEN** no notification request is made

### Requirement: Ordered delivery
A flush SHALL try at most 4 messages, oldest first, and SHALL stop at the first message whose retry time has not come or whose send fails. Each send SHALL be an HTTP POST of the message text to `WATCHDOG_NOTIFY_URL` with a 5-second timeout, without following redirects. Only a 2xx reply SHALL count as accepted; the message SHALL then be removed and the state saved.

#### Scenario: Redirect
- **WHEN** the notification endpoint replies HTTP 302
- **THEN** the redirect is not followed and the message stays queued for retry

#### Scenario: Backlog
- **WHEN** 6 messages are due and the endpoint accepts all of them
- **THEN** one flush sends the oldest 4, and the next flush sends the other 2

### Requirement: Request headers
Each send SHALL carry `User-Agent: wan-watchdog/<version>`, `Content-Type: text/plain; charset=utf-8`, `Title` set to the scope's title, and `Priority: default` for `recovered` and `router_rebooted` and `Priority: high` for every other event. When `WATCHDOG_NOTIFY_TOKEN` is set, it SHALL send `Authorization: Bearer <token>`. The token SHALL NOT be written to the state file.

#### Scenario: Protected topic
- **WHEN** `WATCHDOG_NOTIFY_TOKEN` is `private-token`
- **THEN** the request carries `Authorization: Bearer private-token` and the state file does not contain `private-token`

### Requirement: Retry with backoff
A failed send SHALL add 1 to the message's attempts and set its next attempt to now plus the larger of `min(3600, 60 × 2^min(attempts − 1, 6))` seconds and the reply's `Retry-After` (seconds or an HTTP date). The failure SHALL be logged with the exception type only. Retries SHALL happen at the next flush, not on a timer.

#### Scenario: Second failure
- **WHEN** a message fails for the second time
- **THEN** its next attempt is 120 seconds later

#### Scenario: Rate limited
- **WHEN** the endpoint replies HTTP 429 with `Retry-After: 600` on the first attempt
- **THEN** the next attempt is 600 seconds later

#### Scenario: Retry survives a restart
- **WHEN** a message is waiting for its retry time and the container restarts
- **THEN** the message, its attempt count and its retry time are loaded from the state file and it is sent in order once due
