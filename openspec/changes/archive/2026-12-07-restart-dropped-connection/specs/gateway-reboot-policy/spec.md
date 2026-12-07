## MODIFIED Requirements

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
