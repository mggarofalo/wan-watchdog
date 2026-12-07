# gateway-reboot-policy Specification

## Purpose

Defines when the local watchdog asks the BGW320 gateway to restart and what it records: the per-verdict failure streak, the reboot threshold, the cooldown between reboots, dry run, the post-reboot grace and optional scheduled reboots. How verdicts are reached is in `fault-diagnosis`; how the restart is sent is in `gateway-client`.

## Requirements

### Requirement: Failure streak counts one verdict at a time
A `healthy` verdict SHALL reset the failure count to 0. A failing verdict that differs from the previous cycle's verdict SHALL set the count to 1; the same failing verdict again SHALL add 1. The verdict, the count and the check time SHALL be saved to the state file every cycle.

#### Scenario: Proxy restart followed by a gateway fault
- **WHEN** 4 cycles end in `proxy_down` and the next cycle ends in `inbound_broken`
- **THEN** the failure count is 1, not 5

#### Scenario: Recovery resets the count
- **WHEN** 3 cycles end in `inbound_broken` and the next ends in `healthy`
- **THEN** the failure count is 0 and the log says `recovered after 3 consecutive failures`

#### Scenario: Progress log
- **WHEN** a cycle ends in `wan_down` with count 2 and `WATCHDOG_FAILURES_BEFORE_REBOOT` 5
- **THEN** the log contains `wan_down (2/5): <reason>`

### Requirement: Non-gateway faults are reported, not rebooted
When a failing verdict is not reboot-worthy and its count reaches `WATCHDOG_FAILURES_BEFORE_REBOOT`, the watchdog SHALL queue the local event `diagnosis:<verdict>` with the message `<verdict>; gateway reboot will not help: <reason>` and SHALL NOT request a reboot.

#### Scenario: Proxy down for five cycles
- **WHEN** the verdict is `proxy_down` for 5 consecutive cycles with the default threshold
- **THEN** one `diagnosis:proxy_down` notification is queued and no reboot is requested

#### Scenario: Below the threshold
- **WHEN** the verdict is `app_down` for 4 consecutive cycles
- **THEN** no notification is queued

### Requirement: Reboot threshold
When a reboot-worthy verdict's count reaches `WATCHDOG_FAILURES_BEFORE_REBOOT` (default 5), the watchdog SHALL attempt a reboot with the verdict's reason. It SHALL attempt again on every later cycle with that verdict until a request is recorded.

#### Scenario: Fifth inbound failure
- **WHEN** the fifth consecutive cycle ends in `inbound_broken`
- **THEN** the watchdog attempts a gateway reboot

#### Scenario: Failed request is retried next cycle
- **WHEN** a reboot request fails and the next cycle is still `inbound_broken`
- **THEN** the watchdog attempts the reboot again

### Requirement: Reboot cooldown
When a reboot has been recorded and fewer than `WATCHDOG_MIN_SECONDS_BETWEEN_REBOOTS` (default 21600) seconds have passed since it, an attempt SHALL NOT send a request. It SHALL log `FAULT PERSISTS (<reason>) ...` saying this needs a human, and queue the local event `cooldown`. The cooldown SHALL be checked before dry run and the access code.

#### Scenario: Fault returns an hour after a reboot
- **WHEN** a reboot was recorded 60 minutes ago and the verdict reaches the threshold again
- **THEN** no request is sent and one `cooldown` notification is queued for the incident

#### Scenario: Cooldown over
- **WHEN** the last recorded reboot was 7 hours ago
- **THEN** the attempt proceeds

### Requirement: Dry run never sends a restart
When `WATCHDOG_DRY_RUN` is true, an attempt that passes the cooldown SHALL log `REBOOTING GATEWAY: <reason>` and `WATCHDOG_DRY_RUN is set — not actually sending the restart`, and SHALL NOT contact the gateway, queue a reboot notice or record a reboot. It SHALL still flush the notification outbox.

#### Scenario: Dry-run fault
- **WHEN** dry run is on and `inbound_broken` reaches the threshold
- **THEN** the log shows the reboot decision, no request reaches the gateway and `reboot_count` is unchanged

#### Scenario: Earlier notice delivered during a dry-run fault
- **WHEN** dry run is on, `diagnosis:proxy_down` is waiting in the outbox, and `inbound_broken` then reaches the threshold
- **THEN** that cycle sends `diagnosis:proxy_down` to `WATCHDOG_NOTIFY_URL`

### Requirement: Missing access code blocks the request
When `BGW_ACCESS_CODE` is empty and dry run is off, an attempt SHALL log `no BGW_ACCESS_CODE configured — cannot reboot` and queue the local event `missing_code`.

#### Scenario: Code removed after start-up checks
- **WHEN** a reboot attempt runs with an empty access code
- **THEN** no request is sent and a `missing_code` notification is queued

### Requirement: Notice before the restart request
Before sending a restart, the watchdog SHALL queue the local event `reboot_requested:<n>`, where `<n>` is the recorded reboot count plus 1, with the message `Requesting a gateway reboot: <reason>. Recovery is not yet verified.`, and SHALL try to deliver it first.

#### Scenario: Notice goes out first
- **WHEN** a reboot is requested with notifications enabled
- **THEN** the ntfy request for `reboot_requested:1` is made before the gateway restart request

#### Scenario: Second reboot in one incident
- **WHEN** a reboot was recorded earlier in the same notification incident and a new request is made
- **THEN** a new `reboot_requested:2` notice is queued

### Requirement: Failed restart request
When the gateway client reports an error, the watchdog SHALL log `gateway restart FAILED: <error>`, queue the local event `reboot_failed` with `Gateway restart request failed. Inspect local logs for the gateway error.`, and record nothing.

#### Scenario: Three failed requests
- **WHEN** three consecutive restart requests fail within one incident
- **THEN** one `reboot_requested:<n>` notice and one `reboot_failed` notice are sent in total

### Requirement: Recording a sent restart
After a restart request is accepted, or is sent without an answer, the watchdog SHALL set the last reboot time to now, add 1 to the reboot count, store the reason, reset the failure count to 0, append `{ts, reason}` to the history keeping the last 20 entries, save the state file, and then wait `WATCHDOG_POST_REBOOT_GRACE` (default 420) seconds before anything else runs.

#### Scenario: History limit
- **WHEN** a 21st reboot is recorded
- **THEN** the history holds the 20 most recent entries

#### Scenario: Grace period
- **WHEN** a restart request is accepted
- **THEN** no probe or mesh check runs for the next 420 seconds unless the process is stopped

#### Scenario: Gateway hangs up mid-response to the restart post
- **WHEN** the verdict `inbound_broken` reaches `WATCHDOG_FAILURES_BEFORE_REBOOT` (default 5), the restart post is sent, and the gateway closes the connection before its response is complete
- **THEN** the reboot is recorded (last reboot time now, reboot count +1, failure count 0), the warning `gateway dropped the connection after the restart request was sent (<error>); treating the restart as sent` is logged, the 420-second grace applies, and an attempt on the next cycle is blocked by the cooldown and queues `cooldown` instead of sending another restart

### Requirement: Scheduled reboots
When `WATCHDOG_SCHEDULED_REBOOT_DAYS` is greater than 0, after each loop cycle the watchdog SHALL attempt a reboot with the reason `scheduled reboot every <N>d` once `N` days have passed since the later of the last recorded reboot and the schedule anchor (`schedule_anchor_ts`). With neither set, it SHALL set only the anchor, to now, and not reboot. Scheduled attempts SHALL follow the same cooldown, dry-run and notice rules.

#### Scenario: First start with a schedule
- **WHEN** `WATCHDOG_SCHEDULED_REBOOT_DAYS` is 3 and the state has no last reboot time and no schedule anchor
- **THEN** the schedule anchor is set to now, the last reboot time stays 0, and no reboot is requested

#### Scenario: Fault right after the schedule is enabled
- **WHEN** `WATCHDOG_SCHEDULED_REBOOT_DAYS` is 3, the schedule was anchored 10 minutes ago, no reboot was ever recorded, and the verdict `inbound_broken` reaches `WATCHDOG_FAILURES_BEFORE_REBOOT` (default 5)
- **THEN** the cooldown does not apply and the restart is sent

#### Scenario: Schedule due
- **WHEN** `WATCHDOG_SCHEDULED_REBOOT_DAYS` is 3 and the last recorded reboot was 3 days and 1 minute ago
- **THEN** the watchdog attempts a reboot with reason `scheduled reboot every 3d`, even if the network is healthy

#### Scenario: Schedule due from the anchor
- **WHEN** `WATCHDOG_SCHEDULED_REBOOT_DAYS` is 3, no reboot was ever recorded, and the schedule was anchored 3 days and 1 minute ago
- **THEN** the watchdog attempts a reboot with reason `scheduled reboot every 3d`

#### Scenario: Real reboot restarts the schedule
- **WHEN** `WATCHDOG_SCHEDULED_REBOOT_DAYS` is 3, the schedule was anchored 3 days and 1 minute ago, and a fault-driven reboot was recorded 1 day ago
- **THEN** no scheduled reboot is attempted until 3 days after that fault-driven reboot

#### Scenario: Schedule off
- **WHEN** `WATCHDOG_SCHEDULED_REBOOT_DAYS` is 0
- **THEN** no scheduled reboot is ever attempted
