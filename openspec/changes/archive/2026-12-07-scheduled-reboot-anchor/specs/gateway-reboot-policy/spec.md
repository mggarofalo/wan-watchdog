## MODIFIED Requirements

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
