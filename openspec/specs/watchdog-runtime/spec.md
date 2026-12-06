# watchdog-runtime Specification

## Purpose

Defines how the local watchdog process runs: its command-line modes, start-up order, the main loop, graceful stop, logging and the persisted state file. What happens inside one check cycle is in `fault-diagnosis` and `gateway-reboot-policy`.

## Requirements

### Requirement: Command-line modes
`watchdog.py` SHALL accept `--once`, `--test`, `--mesh-test` and `--verbose`. With none of the mode flags it SHALL run the monitoring loop until stopped. `--verbose` SHALL log at debug level; otherwise the level SHALL be info. Log lines SHALL go to standard output as `<YYYY-MM-DD HH:MM:SS> <LEVEL> <message>`.

#### Scenario: Verbose logging
- **WHEN** the watchdog starts with `--verbose`
- **THEN** debug lines, including health-server access lines, appear in the log

### Requirement: Single-cycle mode
With `--once`, the watchdog SHALL start the health server, run one check cycle that may notify and reboot, run one mesh check without starting the syslog receiver when the mesh monitor is configured, and exit with status 0. It SHALL skip the start-up delay, the start-up gateway login check and the scheduled-reboot check.

#### Scenario: One cycle then exit
- **WHEN** the watchdog runs with `--once` and valid settings
- **THEN** it probes once, logs the probe results, and exits with status 0 without waiting `WATCHDOG_STARTUP_DELAY`

### Requirement: Test mode
With `--test`, the watchdog SHALL start the health server, log the gateway's broadband state, public IPv4 address and uptime in days, check the access code by logging in when one is set, log the DNS check of the external hostname, run one cycle that never notifies or reboots, run one mesh check without syslog when a router is configured, and exit with status 0.

#### Scenario: Access code accepted
- **WHEN** `--test` runs and the gateway accepts `BGW_ACCESS_CODE`
- **THEN** the log contains `access code accepted — a reboot could be issued if needed` and a line `verdict: <verdict>`

#### Scenario: No access code
- **WHEN** `--test` runs without `BGW_ACCESS_CODE`
- **THEN** the log contains `no BGW_ACCESS_CODE set — reboots would not work` and the cycle still runs

#### Scenario: Access code rejected
- **WHEN** `--test` runs and the gateway rejects the access code
- **THEN** the log contains `ACCESS CODE CHECK FAILED: <reason>` and the process still exits with status 0

#### Scenario: Gateway status unreadable
- **WHEN** `--test` runs and the gateway's broadband page cannot be fetched
- **THEN** the log contains `cannot read gateway status: <reason>` and the remaining checks still run

#### Scenario: Test mode may update persisted probe state
- **WHEN** `--test` runs a cycle with a failing verdict
- **THEN** no notification is queued and no reboot is requested, but the state file is saved with the new verdict and failure count

### Requirement: DNS check of the external hostname
In test mode the watchdog SHALL resolve the host in `WATCHDOG_EXTERNAL_URL` and log a warning when the gateway's public IPv4 address is among the results, because a DNS-only record makes the probe hairpin instead of leaving the network.

#### Scenario: DNS-only record
- **WHEN** the health hostname resolves to the gateway's public IPv4 address `203.0.113.7`
- **THEN** the log contains `WARNING: <host> resolves to 203.0.113.7, your own public IP` and explains that the probe will hairpin

#### Scenario: Proxied record
- **WHEN** the hostname resolves only to other addresses
- **THEN** the log contains `<host> -> <addresses> (proxied; the probe will leave the network)`

#### Scenario: Lookup failure
- **WHEN** the hostname cannot be resolved
- **THEN** the log contains `DNS lookup for <host> failed: <reason>`

### Requirement: Mesh-only test mode
With `--mesh-test`, the watchdog SHALL check only the router: it SHALL start no health server and no syslog receiver, run no gateway probes, queue no notifications and not save the state file. It SHALL log one line `mesh: router <status>; nodes <alias>=online|OFFLINE, ...; problems <events or none>`.

#### Scenario: Router healthy
- **WHEN** `--mesh-test` runs and the router API answers with its node list
- **THEN** the process exits with status 0

#### Scenario: Router not configured
- **WHEN** `--mesh-test` runs with `MESH_ROUTER_URL` empty
- **THEN** the log contains `MESH_ROUTER_URL is not set; nothing to test` and the process exits with status 2

#### Scenario: Router unreachable or login rejected
- **WHEN** `--mesh-test` runs and the router API fails or rejects the login
- **THEN** the process exits with status 1

#### Scenario: Safe inside the running container
- **WHEN** `--mesh-test` runs inside a container whose watchdog already holds the health port and syslog port
- **THEN** it binds neither port and leaves the running watchdog's state file unchanged

### Requirement: Loop start-up order
In loop mode the watchdog SHALL start the health server, then start the mesh monitor (binding the syslog port when enabled), then log its settings, then wait `WATCHDOG_STARTUP_DELAY` seconds, then log in to the gateway once, then begin check cycles. A failed start-up login SHALL be logged as `gateway login failed at startup: <reason> — reboots will not work` and SHALL NOT stop the watchdog.

#### Scenario: Health endpoint answers during the start-up delay
- **WHEN** the watchdog is in its 15-second start-up delay
- **THEN** `/healthz` already answers with HTTP 200

#### Scenario: Wrong access code at start-up
- **WHEN** the gateway rejects the access code at start-up
- **THEN** the error is logged and check cycles begin anyway

#### Scenario: Dry-run marker in the start-up line
- **WHEN** `WATCHDOG_DRY_RUN` is true
- **THEN** the start-up line ends with `[DRY RUN]`

### Requirement: Check cycles repeat after a fixed wait
After each cycle and scheduled-reboot check, the loop SHALL wait `WATCHDOG_CHECK_INTERVAL` seconds before the next cycle. The wait SHALL start when the cycle ends, so the time between cycles is the cycle's duration plus the interval.

#### Scenario: Slow cycle
- **WHEN** a cycle takes 45 seconds and `WATCHDOG_CHECK_INTERVAL` is 60
- **THEN** the next cycle starts about 105 seconds after the previous one started

### Requirement: Errors do not stop the loop
An unexpected error inside a check cycle or the scheduled-reboot check SHALL be logged as `unhandled error in check cycle: <error>` with its traceback, and the loop SHALL continue with the next wait.

#### Scenario: Unexpected exception
- **WHEN** a cycle raises an exception that no probe handles
- **THEN** the error and traceback are logged and the next cycle runs after the interval

### Requirement: Prompt graceful stop
On SIGTERM or SIGINT the watchdog SHALL log `received <SIGNAME> — shutting down`, end every wait at once (including the start-up delay and the post-reboot grace), log `stopped` and exit with status 0.

#### Scenario: docker stop during post-reboot grace
- **WHEN** the container receives SIGTERM during the 420-second post-reboot grace
- **THEN** the process exits within moments, without waiting for Docker's kill timeout

#### Scenario: Stop during start-up delay
- **WHEN** SIGTERM arrives during `WATCHDOG_STARTUP_DELAY`
- **THEN** the process exits with status 0 before any check cycle runs

### Requirement: Persisted state file
The watchdog SHALL keep its state as JSON at `WATCHDOG_STATE_FILE`: failure count, last verdict and check time, reboot time, count, reason and history, both notification incidents and healthy streaks, the notification outbox, and mesh counters and last mesh summary. It SHALL write to `<name>.tmp` and rename it over the file, creating parent directories as needed.

#### Scenario: Reboot history survives a restart
- **WHEN** the container restarts 1 hour after a recorded reboot with a 21600-second cooldown
- **THEN** the loaded state still blocks another reboot for the remaining 5 hours

#### Scenario: Write failure
- **WHEN** the state directory is not writable
- **THEN** the watchdog logs `could not persist state to <path>: <reason>` and keeps running

### Requirement: Tolerant state loading
A missing, unreadable or invalid state file SHALL load as default state. Keys the current version does not know SHALL be ignored, and fields missing from an older file SHALL take their defaults.

#### Scenario: State from an older release
- **WHEN** the state file holds only `{"last_reboot_ts": 123, "reboot_count": 4}`
- **THEN** it loads with those two values, an empty notification outbox and empty mesh state

#### Scenario: Corrupt file
- **WHEN** the state file contains text that is not JSON
- **THEN** the watchdog starts with default state
