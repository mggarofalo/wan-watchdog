## MODIFIED Requirements

### Requirement: Boot grace for satellites
While the router's uptime is below `MESH_BOOT_GRACE` (default 600) seconds, offline satellites SHALL NOT be counted, and every offline count below `MESH_OFFLINE_CHECKS` SHALL be reset to 0, as SHALL a detected router restart (see "Router restart notice") past the grace. A satellite whose count has reached `MESH_OFFLINE_CHECKS` SHALL keep its count and stay reported while offline, so its incident is not declared recovered.

#### Scenario: Manual router reboot
- **WHEN** the router has been up 285 seconds and a satellite is still rejoining
- **THEN** no `node_offline` event is reported

#### Scenario: Satellite was nearly at the limit before the reboot
- **WHEN** `MESH_OFFLINE_CHECKS` is 5, a satellite has been offline for 4 checks at uptime 86400, the router reboots, and the satellite is still offline at uptime 610
- **THEN** no `node_offline:<MAC>` is reported at uptime 610, and it is reported only after 5 offline checks past the grace

#### Scenario: Restart first seen after the grace
- **WHEN** `MESH_OFFLINE_CHECKS` is 5, a satellite has been offline for 4 checks at uptime 86400, and the next successful check reads uptime 900 with the satellite still offline
- **THEN** that check counts it as 1, not 5, and no `node_offline:<MAC>` is reported

#### Scenario: Alerted satellite stays offline through a reboot
- **WHEN** `node_offline:<MAC>` has been reported for a satellite, the router reboots, and the satellite stays offline through the grace
- **THEN** the satellite stays reported on every check and no `recovered` is queued
