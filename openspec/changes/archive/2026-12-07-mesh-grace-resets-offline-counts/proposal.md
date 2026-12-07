## Why

During `MESH_BOOT_GRACE` (default 600 s) the router mesh monitor skips offline satellites but keeps their existing offline counts. A satellite that had reached 4 of `MESH_OFFLINE_CHECKS` = 5 before a router reboot, and is still rejoining when grace ends, reports `node_offline:<MAC>` on the first check after grace instead of after another full `MESH_OFFLINE_CHECKS` checks.

## What Changes

- While the router's uptime is below `MESH_BOOT_GRACE`, the monitor clears every offline count that has not yet reached `MESH_OFFLINE_CHECKS`.
- When it sees the router restart (uptime more than 60 s lower than the previous check), it clears those counts too, which covers a restart the monitor first notices after grace has already ended (for example, the watchdog was down during the router boot).
- So every satellite gets the full `MESH_OFFLINE_CHECKS` after a router boot before `node_offline:<MAC>` is reported.
- A satellite that has already alerted keeps its count and stays reported through the grace, so its open incident is not declared `recovered` while it is still offline (previously the grace hid it and three grace checks could close the incident).
- `docs/router-mesh.md` says counts restart after a router boot.

Out of scope: syslog pattern counting, `router_unreachable` counting, and the grace length.

Can this make the watchdog request a gateway reboot where it does not today? No. The router mesh monitor never reboots anything; this only delays a `node_offline` alert.

State file: no field added or renamed; `mesh_offline_counts` is cleared at different times. State written by the previous release loads unchanged.

Environment variables: none added, renamed or given a new default.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `router-mesh-monitor`: "Boot grace for satellites" resets counts instead of keeping them.

## Impact

`mesh.py` (`MeshMonitor` router check), `test_mesh.py`, `docs/router-mesh.md`.
