# router-mesh-monitor Specification

## Purpose

Defines the optional ASUS AiMesh monitor inside the local watchdog: reading node status and uptime from the router's web API, turning offline satellites, API failures, rejected logins and the syslog beacon-failure pattern into `mesh` notifications, and when the checks run. It tells the owner the router needs a reboot; it never reboots anything. Receiving the syslog itself is in `router-syslog-capture`.

## Requirements

### Requirement: Parts are enabled independently
Router API polling SHALL run only when `MESH_ROUTER_URL` is set. Syslog pattern checks SHALL run only when `MESH_SYSLOG_PORT` is not 0. When neither is enabled, no mesh check SHALL run.

#### Scenario: Syslog only
- **WHEN** `MESH_SYSLOG_PORT` is 5514 and `MESH_ROUTER_URL` is empty
- **THEN** mesh checks evaluate only the syslog pattern and make no router requests

### Requirement: Router login
The monitor SHALL log in by posting `login_authorization` = Base64 of `<MESH_ROUTER_USER>:<MESH_ROUTER_PASSWORD>` to `<MESH_ROUTER_URL>/login.cgi` with `User-Agent: asusrouter-Android-DUTUtil-1.0.0.245` and `Referer: <MESH_ROUTER_URL>/Main_Login.asp`, and keep the returned `asus_token`. A JSON reply without a token, or HTTP 401 or 403, SHALL be a login rejection.

#### Scenario: Wrong password
- **WHEN** the router replies `{"error_status": 3}`
- **THEN** the login is rejected with `login rejected (error_status 3)`

#### Scenario: Mobile-app session
- **WHEN** the monitor polls the router
- **THEN** it uses the mobile-app user agent, so the owner's web session is not signed out

### Requirement: Node and uptime read
Each router check SHALL post `hook=get_cfg_clientlist();uptime()` to `/appGet.cgi` with `Cookie: asus_token=<token>`. A non-JSON reply SHALL mean the session expired: the monitor SHALL log in again and retry once, then fail. A reply without a non-empty node list SHALL fail with `reply has no AiMesh node list (is AiMesh enabled?)`.

#### Scenario: Expired session
- **WHEN** the router answers the hook request with an HTML page
- **THEN** the monitor logs in again, repeats the request once and uses the new token

### Requirement: Node fields
For each node the monitor SHALL read the MAC address in upper case, the alias (or the MAC when the alias is empty), online when `online` is `"1"`, and primary when it is first in the list or its `re_path` is `"0"`. Uptime SHALL be the number in `(<N> secs since boot)`, or unknown when absent.

#### Scenario: Main router listed first
- **WHEN** the node list is Basement, Living Room, Gaming Room
- **THEN** Basement is the primary node and is never reported offline

### Requirement: Offline satellite alert
For each non-primary node that is offline, the monitor SHALL add 1 to that MAC's offline count; a node that is online SHALL have its count cleared, and a MAC no longer listed SHALL be forgotten. When a count reaches `MESH_OFFLINE_CHECKS` (default 5), the check SHALL report event `node_offline:<MAC>`.

#### Scenario: Satellite drops
- **WHEN** satellite `Living Room` (`AA:BB:CC:00:00:01`) is offline for 5 consecutive checks
- **THEN** event `node_offline:AA:BB:CC:00:00:01` is reported with a message starting `Router needs a reboot: satellite Living Room (AA:BB:CC:00:00:01) has been offline for 5 checks`

#### Scenario: Four checks only
- **WHEN** a satellite is offline for 4 checks and online on the fifth
- **THEN** no event is reported and its count is cleared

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

### Requirement: Router restart notice
When a successful check reads an uptime more than 60 seconds lower than the previous check's non-zero uptime, the monitor SHALL send a one-off `router_rebooted` notice `Router restarted at <YYYY-MM-DD HH:MM> (up <N> min).` in the mesh scope.

#### Scenario: Uptime goes backwards
- **WHEN** the previous check read 86400 seconds and this check reads 285
- **THEN** a `router_rebooted` notice is queued and no mesh incident is opened

### Requirement: Router API unreachable
When the router check fails for any reason other than a login rejection, the monitor SHALL add 1 to the consecutive failure count, and report event `router_unreachable` with `Router API unreachable for <N> checks: <error>` once the count reaches `MESH_OFFLINE_CHECKS`. A successful check SHALL reset the count.

#### Scenario: Router offline briefly
- **WHEN** the router API fails 4 times and then answers
- **THEN** no event is reported and the count returns to 0

### Requirement: Login backoff
After a login rejection the monitor SHALL make no router request for 900 seconds and SHALL report event `login_failed` on every check during that time.

#### Scenario: Bad password
- **WHEN** the router rejects the credentials
- **THEN** the next router request is made 15 minutes later, and the first message says `retrying in 15 min`

### Requirement: Beacon-failure pattern alert
When syslog capture is on and at least `MESH_SYSLOG_THRESHOLD` (default 20) lines matching the pattern arrived in the last 300 seconds, the check SHALL report event `syslog_pattern` with a message starting `Router needs a reboot: <N> wireless beacon failures in the last 5 min.`

#### Scenario: Radio loop
- **WHEN** 25 lines containing `Beacon set security failed` arrive within 5 minutes
- **THEN** event `syslog_pattern` is reported

### Requirement: Mesh alerts go to the mesh scope
After each check the monitor SHALL count the check as healthy for the mesh scope only when it reported no events, queue each reported event in the mesh scope, save the state file and flush the outbox. It SHALL NOT reboot the router or the gateway.

#### Scenario: Recovery
- **WHEN** a satellite comes back and the next 3 checks report no events
- **THEN** a mesh `recovered` message is queued and the mesh incident closes

### Requirement: Last check summary
Each check SHALL record a summary with its time, the router result (`ok`, `login backoff`, `login failed: <error>` or `unreachable (<N>): <error>`), the uptime and node list on success, the syslog counters and `pattern_hits_5min` when syslog is on, and the list of reported events. `/status` SHALL expose it as `mesh`.

#### Scenario: Healthy router in status
- **WHEN** an authorised client reads `/status` after a successful mesh check
- **THEN** `mesh.router` is `ok` and `mesh.nodes` lists every node's alias, MAC, online and primary flags

### Requirement: Transitions are logged once
The monitor SHALL log a warning the first time an event appears and `mesh: cleared <event>` when it stops, not on every check in between.

#### Scenario: Ongoing fault
- **WHEN** the same satellite stays offline for 10 checks after alerting
- **THEN** one warning is logged for it

### Requirement: Check cadence
In loop mode, mesh checks SHALL run every `MESH_CHECK_INTERVAL` seconds on the main thread, between gateway cycles and independent of `WATCHDOG_CHECK_INTERVAL`, with the first check after the first gateway cycle. They SHALL pause during the post-reboot grace. An error in a mesh check SHALL be logged as `unhandled error in mesh check: <error>` and SHALL NOT affect gateway checks.

#### Scenario: Slow gateway interval
- **WHEN** `WATCHDOG_CHECK_INTERVAL` is 300 and `MESH_CHECK_INTERVAL` is 60
- **THEN** about 5 mesh checks run between consecutive gateway cycles

#### Scenario: Monitor disabled
- **WHEN** no mesh part is enabled
- **THEN** the loop waits the gateway interval in one wait
