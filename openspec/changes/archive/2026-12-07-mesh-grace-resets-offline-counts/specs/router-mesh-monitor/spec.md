## MODIFIED Requirements

### Requirement: Boot grace for satellites
While the router's uptime is below `MESH_BOOT_GRACE` (default 600) seconds, offline satellites SHALL NOT be counted, and every satellite's offline count SHALL be reset to 0. A detected router restart (see "Router restart notice") SHALL also reset every offline count, even when the uptime is already past `MESH_BOOT_GRACE`.

#### Scenario: Manual router reboot
- **WHEN** the router has been up 285 seconds and a satellite is still rejoining
- **THEN** no `node_offline` event is reported

#### Scenario: Satellite was nearly at the limit before the reboot
- **WHEN** `MESH_OFFLINE_CHECKS` is 5, a satellite has been offline for 4 checks at uptime 86400, the router reboots, and the satellite is still offline at uptime 610
- **THEN** no `node_offline:<MAC>` is reported at uptime 610, and it is reported only after 5 offline checks past the grace

#### Scenario: Restart first seen after the grace
- **WHEN** `MESH_OFFLINE_CHECKS` is 5, a satellite has been offline for 4 checks at uptime 86400, and the next successful check reads uptime 900 with the satellite still offline
- **THEN** that check counts it as 1, not 5, and no `node_offline:<MAC>` is reported
