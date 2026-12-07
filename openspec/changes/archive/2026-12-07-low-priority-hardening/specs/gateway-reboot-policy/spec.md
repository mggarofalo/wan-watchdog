## MODIFIED Requirements

### Requirement: Dry run never sends a restart
When `WATCHDOG_DRY_RUN` is true, an attempt that passes the cooldown SHALL log `REBOOTING GATEWAY: <reason>` and `WATCHDOG_DRY_RUN is set — not actually sending the restart`, and SHALL NOT contact the gateway, queue a reboot notice or record a reboot. It SHALL still flush the notification outbox.

#### Scenario: Dry-run fault
- **WHEN** dry run is on and `inbound_broken` reaches the threshold
- **THEN** the log shows the reboot decision, no request reaches the gateway and `reboot_count` is unchanged

#### Scenario: Earlier notice delivered during a dry-run fault
- **WHEN** dry run is on, `diagnosis:proxy_down` is waiting in the outbox, and `inbound_broken` then reaches the threshold
- **THEN** that cycle sends `diagnosis:proxy_down` to `WATCHDOG_NOTIFY_URL`
