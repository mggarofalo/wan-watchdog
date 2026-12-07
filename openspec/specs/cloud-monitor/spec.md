# cloud-monitor Specification

## Purpose

Defines the Cloudflare Worker in `cloud-monitor/` that checks the home's public health endpoint from outside every five minutes and sends one outage alert and one recovery alert per incident through ntfy, even when the home WAN is down. One Durable Object holds incident state and the pending-notification outbox. It never reboots or power-cycles anything.

## Requirements

### Requirement: Configuration validation
Before probing, the monitor SHALL require `HEALTH_URL` and `NTFY_URL` to be HTTPS URLs without a user name, password or fragment, and not on `example.com` or a subdomain of it. `FAILURES_TO_OPEN` (default 2) and `SUCCESSES_TO_CLOSE` (default 3) SHALL be integers from 1 to 100. Invalid configuration SHALL fail the run without probing or sending.

#### Scenario: Template URL left in place
- **WHEN** `HEALTH_URL` is `https://health.example.com/healthz`
- **THEN** the run fails with `Configure HEALTH_URL before enabling the monitor` and no probe is made

#### Scenario: Plain HTTP topic
- **WHEN** `NTFY_URL` is `http://ntfy.sh/topic`
- **THEN** the run fails with `NTFY_URL must be HTTPS without credentials or a fragment`

#### Scenario: Threshold out of range
- **WHEN** `FAILURES_TO_OPEN` is `0` or `1.5`
- **THEN** the run fails with `Monitor thresholds must be integers between 1 and 100`

### Requirement: Cron-driven checks through one Durable Object
A cron trigger `*/5 * * * *` SHALL send the scheduled time as `POST /check` to the Durable Object named `home`. A non-2xx reply SHALL fail the scheduled run with `Monitor failed: HTTP <status>`.

#### Scenario: Scheduled run
- **WHEN** the cron fires
- **THEN** the `home` object runs one check and replies with JSON `{incidentId, pendingNotifications}`

### Requirement: No public check endpoint
The Worker's public HTTP handler SHALL answer every request with HTTP 404 `Not found`. The Durable Object SHALL answer anything other than `POST /check` with HTTP 404.

#### Scenario: Public request
- **WHEN** anyone requests the Worker's URL
- **THEN** the reply is HTTP 404 and no check runs

### Requirement: One probe per five-minute slot
The monitor SHALL derive the slot as the scheduled time in milliseconds divided by 300000, rounded down, and probe only when the slot is later than the last probed slot. A scheduled time that is not a non-negative safe integer SHALL fail the run. A check that arrives while another is running SHALL share the running check's result.

#### Scenario: Duplicate trigger
- **WHEN** two checks arrive for the same slot
- **THEN** only one probe is made and the failure streak moves once

#### Scenario: Stale trigger
- **WHEN** a check arrives with a scheduled time in an earlier slot than the last probed one
- **THEN** no probe is made, but pending notifications are still delivered

### Requirement: Health probe request
The probe SHALL GET `HEALTH_URL` with a fresh `_monitor=<UUID>` query parameter, `Cache-Control: no-cache, no-store`, `Accept: application/json`, Cloudflare caching off, redirects not followed and a 15-second timeout.

#### Scenario: Cache bypass
- **WHEN** two probes run
- **THEN** their URLs carry different `_monitor` values and neither is served from Cloudflare's cache

### Requirement: Health reply validation
A probe SHALL pass only on HTTP 200 with a body of at most 4096 bytes that parses as JSON with `status` `ok`, a non-empty string `instance`, a non-empty string `version` and a finite number `ts` within 120 seconds of the Worker's clock. The instance ID SHALL NOT be pinned between probes.

#### Scenario: Redirect
- **WHEN** the endpoint replies HTTP 301
- **THEN** the probe fails with detail `HTTP 301`

#### Scenario: Wrong JSON
- **WHEN** the endpoint replies HTTP 200 with `{"status": "ok"}`
- **THEN** the probe fails with detail `Invalid watchdog health response`

#### Scenario: Stale timestamp
- **WHEN** the reply's `ts` is 180 seconds behind the Worker's clock
- **THEN** the probe fails with detail `Stale health response or origin clock skew over 120s`

#### Scenario: Oversized or unreachable
- **WHEN** the body exceeds 4096 bytes, or the request errors or times out
- **THEN** the probe fails with detail `Probe failed (<error name>)`

#### Scenario: Container restarted
- **WHEN** consecutive probes return different `instance` values with fresh timestamps
- **THEN** both probes pass

### Requirement: Incident opens after consecutive failures
A failed probe SHALL reset the success streak, add 1 to the failure streak (up to `FAILURES_TO_OPEN`) and record the first failure time. When no incident is open and the streak reaches `FAILURES_TO_OPEN`, the monitor SHALL open an incident (UUID, start = first failure time) and queue one `outage` alert.

#### Scenario: Two failures
- **WHEN** two consecutive probes fail with the default threshold
- **THEN** one incident opens and one outage alert is queued

#### Scenario: Long outage
- **WHEN** probes keep failing for 4.5 hours
- **THEN** only one outage alert is sent and the incident ID stays the same, even if the Durable Object is evicted and re-created

#### Scenario: Isolated failure
- **WHEN** one probe fails and the next succeeds
- **THEN** no incident opens and the first failure time is cleared

### Requirement: Incident closes after consecutive successes
A passing probe SHALL reset the failure streak and add 1 to the success streak (up to `SUCCESSES_TO_CLOSE`). When an incident is open and the streak reaches `SUCCESSES_TO_CLOSE`, the monitor SHALL queue one `recovery` alert, record the closed incident and clear it, so the next outage alerts again.

#### Scenario: Brief recovery
- **WHEN** an incident is open and probes go pass, fail, pass
- **THEN** the incident stays open and no recovery alert is queued

#### Scenario: Confirmed recovery
- **WHEN** 3 consecutive probes pass during an open incident that started 35 minutes earlier
- **THEN** a recovery alert saying `Recovery confirmed after 35 minutes` is queued and the incident closes

### Requirement: Alert content
The outage alert SHALL have the title `Home health endpoint unreachable` and the text `Incident <id>. First observed failure: <ISO time>. <probe detail>. The external monitor cannot identify which home component failed.` The recovery alert SHALL have the title `Home health endpoint recovered` and the text `Incident <id>. Recovery confirmed after <N> minutes since the first observed failure (<ISO time>).`

#### Scenario: Outage text
- **WHEN** an incident opens after HTTP 522 failures
- **THEN** the outage alert text includes `HTTP 522` and says the monitor cannot identify the failed component

### Requirement: State is saved before sending
The monitor SHALL save its state, including the outbox, under the storage key `state` before attempting any delivery. When saving fails, the run SHALL fail and nothing SHALL be sent.

#### Scenario: Storage failure
- **WHEN** the Durable Object storage write fails
- **THEN** the run errors and no ntfy request is made

### Requirement: Ordered delivery with backoff
Each run SHALL try at most 4 queued alerts, oldest first, stopping at the first that is not yet due or not accepted. Each SHALL be a POST to `NTFY_URL` with `Title`, `Priority` (`high` for outage, `default` for recovery), `Tags` (`warning` or `white_check_mark`), a bearer token when `NTFY_TOKEN` is set, a 10-second timeout and no redirects. A failure SHALL wait the larger of `min(3600000, 300000 × 2^min(attempts − 1, 4))` ms and `Retry-After`.

#### Scenario: ntfy down
- **WHEN** the first delivery attempt fails with a network error
- **THEN** the alert stays first in the outbox and its next attempt is 5 minutes later

#### Scenario: Retry-After honoured
- **WHEN** ntfy replies HTTP 429 with `Retry-After: 1800`
- **THEN** the next attempt is 30 minutes later

#### Scenario: Outage and recovery both pending
- **WHEN** ntfy was down for a whole incident and comes back
- **THEN** the outage alert is delivered before the recovery alert, each with its original incident times

### Requirement: Structured logs without secrets
Each probe SHALL log JSON `{"event": "check", "at", "ok", "detail", "incidentId"}` and each delivery attempt `{"event": "notification", "id", "accepted", "status"}`, where `status` is the HTTP status or `network_error`. Logs SHALL NOT contain `NTFY_TOKEN`.

#### Scenario: Healthy and silent
- **WHEN** a probe passes with no incident open
- **THEN** the log shows `event` `check`, `ok` true and `incidentId` null, and nothing is sent
