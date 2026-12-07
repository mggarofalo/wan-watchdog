# watchdog-configuration Specification

## Purpose

Defines how the local watchdog reads its settings: every setting is an environment variable, with the defaults, parsing rules, lower bounds and start-up checks below. Covers `watchdog.py` configuration loading only; what each setting does is specified in the capability that uses it.

## Requirements

### Requirement: Settings come only from environment variables
The local watchdog SHALL read every setting from an environment variable and SHALL NOT read a configuration file. String values SHALL have outer whitespace trimmed, except `MESH_ROUTER_PASSWORD`, which SHALL be used exactly as given.

#### Scenario: Trimmed value
- **WHEN** `WATCHDOG_EXTERNAL_URL` is set to `"  https://health.example.net/healthz  "`
- **THEN** the external probe uses `https://health.example.net/healthz`

#### Scenario: Password kept verbatim
- **WHEN** `MESH_ROUTER_PASSWORD` is set to `" secret "`
- **THEN** the router login uses ` secret ` including both spaces

### Requirement: Defaults for each setting
When a variable is not set, the watchdog SHALL use these defaults: `BGW_GATEWAY_HOST` `192.168.1.254`, `WATCHDOG_PORT` `8080`, `WATCHDOG_LOCAL_URL` `http://127.0.0.1:<WATCHDOG_PORT>/healthz`, `WATCHDOG_OUTBOUND_URL` `https://1.1.1.1/cdn-cgi/trace`, `WATCHDOG_BIND` `0.0.0.0`, `WATCHDOG_STATE_FILE` `/data/state.json`, `MESH_ROUTER_USER` `admin`, `MESH_LOG_DIR` `/data/router-logs`, `MESH_SYSLOG_PATTERN` `Beacon set security failed|ADD/SET beacon failed`.

#### Scenario: Local URL follows the port
- **WHEN** `WATCHDOG_PORT` is `9090` and `WATCHDOG_LOCAL_URL` is not set
- **THEN** the local probe fetches `http://127.0.0.1:9090/healthz`

#### Scenario: Gateway address default
- **WHEN** `BGW_GATEWAY_HOST` is not set
- **THEN** gateway requests go to `http://192.168.1.254`

### Requirement: Numeric defaults
When a numeric variable is unset or empty, the watchdog SHALL use: `WATCHDOG_CHECK_INTERVAL` 60, `WATCHDOG_PROBE_TIMEOUT` 20, `WATCHDOG_FAILURES_BEFORE_REBOOT` 5, `WATCHDOG_MIN_SECONDS_BETWEEN_REBOOTS` 21600, `WATCHDOG_POST_REBOOT_GRACE` 420, `WATCHDOG_SCHEDULED_REBOOT_DAYS` 0, `WATCHDOG_STARTUP_DELAY` 15, `MESH_OFFLINE_CHECKS` 5, `MESH_CHECK_INTERVAL` 60, `MESH_BOOT_GRACE` 600, `MESH_SYSLOG_PORT` 0, `MESH_SYSLOG_THRESHOLD` 20, `MESH_LOG_RETENTION_DAYS` 30, `MESH_LOG_MAX_MB_PER_DAY` 100.

#### Scenario: Empty numeric value
- **WHEN** `WATCHDOG_CHECK_INTERVAL` is set to an empty string
- **THEN** the check interval is 60 seconds

#### Scenario: Unset numeric value
- **WHEN** `WATCHDOG_FAILURES_BEFORE_REBOOT` is not set
- **THEN** a reboot-worthy verdict needs 5 consecutive failures before a reboot

### Requirement: Invalid integers stop start-up
A numeric variable whose value is not an integer SHALL stop the process with exit status 1 and the message `<NAME> must be an integer, got '<value>'`.

#### Scenario: Non-numeric interval
- **WHEN** `WATCHDOG_CHECK_INTERVAL` is `5m`
- **THEN** the process exits with status 1 and prints `WATCHDOG_CHECK_INTERVAL must be an integer, got '5m'`

### Requirement: Boolean parsing
`WATCHDOG_DRY_RUN` (default false) and `WATCHDOG_VERIFY_INSTANCE` (default true) SHALL be true when the value, ignoring case, is `1`, `true`, `yes` or `on`. An empty or unset value SHALL use the default. Any other value SHALL be false.

#### Scenario: Dry run spelled in capitals
- **WHEN** `WATCHDOG_DRY_RUN` is `TRUE`
- **THEN** dry run is on

#### Scenario: Unrecognised boolean
- **WHEN** `WATCHDOG_VERIFY_INSTANCE` is `enabled`
- **THEN** instance verification is off

### Requirement: An empty string disables optional string settings
A string variable that is set to an empty string SHALL be empty, not its default. An empty `WATCHDOG_LOCAL_URL`, `WATCHDOG_PROXY_URL`, `WATCHDOG_NOTIFY_URL`, `WATCHDOG_STATUS_TOKEN`, `MESH_ROUTER_URL` or `MESH_SYSLOG_PATTERN` SHALL turn off the feature it controls.

#### Scenario: Local probe turned off
- **WHEN** `WATCHDOG_LOCAL_URL` is set to `""`
- **THEN** no local probe runs and the verdict is decided without it

#### Scenario: Pattern alerts turned off
- **WHEN** `MESH_SYSLOG_PATTERN` is set to `""` and syslog capture is on
- **THEN** syslog lines are still written to file but none counts toward the `syslog_pattern` alert

### Requirement: Lower bounds for mesh settings
The watchdog SHALL raise values below these minimums to the minimum: `MESH_OFFLINE_CHECKS` 1, `MESH_CHECK_INTERVAL` 10, `MESH_SYSLOG_THRESHOLD` 1, `MESH_LOG_MAX_MB_PER_DAY` 1.

#### Scenario: Interval below the minimum
- **WHEN** `MESH_CHECK_INTERVAL` is `3`
- **THEN** mesh checks run every 10 seconds

#### Scenario: Zero offline checks
- **WHEN** `MESH_OFFLINE_CHECKS` is `0`
- **THEN** a satellite alert needs 1 offline check

### Requirement: Required settings are checked at start-up
Start-up SHALL stop with exit status 1, before any probe or server starts, in this order of checks: when `MESH_ROUTER_URL` is set and `MESH_ROUTER_PASSWORD` is empty, with `MESH_ROUTER_URL is set but MESH_ROUTER_PASSWORD is empty`; when `WATCHDOG_EXTERNAL_URL` is empty, with `WATCHDOG_EXTERNAL_URL is required (e.g. https://health.example.com/healthz)`; when `BGW_ACCESS_CODE` is empty outside `--test` and `--mesh-test`, with `BGW_ACCESS_CODE is required to issue reboots`.

#### Scenario: No external URL
- **WHEN** the watchdog starts with `--once` and no `WATCHDOG_EXTERNAL_URL`
- **THEN** it exits with status 1 and prints `WATCHDOG_EXTERNAL_URL is required (e.g. https://health.example.com/healthz)`

#### Scenario: Test mode without an access code
- **WHEN** the watchdog starts with `--test`, a valid `WATCHDOG_EXTERNAL_URL` and no `BGW_ACCESS_CODE`
- **THEN** start-up continues

#### Scenario: Normal mode without an access code
- **WHEN** the watchdog starts with no arguments and no `BGW_ACCESS_CODE`
- **THEN** it exits with status 1 and prints `BGW_ACCESS_CODE is required to issue reboots`

#### Scenario: Router URL without a password
- **WHEN** `MESH_ROUTER_URL` is `http://192.168.1.1` and `MESH_ROUTER_PASSWORD` is empty
- **THEN** the process exits with status 1 and prints `MESH_ROUTER_URL is set but MESH_ROUTER_PASSWORD is empty`, even when `WATCHDOG_EXTERNAL_URL` is also missing

### Requirement: Syslog pattern is checked at start-up
When `MESH_SYSLOG_PORT` is greater than 0, start-up SHALL stop with exit status 1 and `MESH_SYSLOG_PATTERN is not a valid regular expression: <error>`, before any probe or server starts, when `MESH_SYSLOG_PATTERN` does not compile. The check SHALL run right after the `MESH_ROUTER_PASSWORD` check and before the other required-setting checks.

#### Scenario: Invalid syslog pattern
- **WHEN** `MESH_SYSLOG_PORT` is 5514 and `MESH_SYSLOG_PATTERN` is `Beacon(`
- **THEN** the process exits with status 1 and prints `MESH_SYSLOG_PATTERN is not a valid regular expression: <error>`, with no traceback

#### Scenario: Pattern ignored without syslog capture
- **WHEN** `MESH_SYSLOG_PORT` is 0 and `MESH_SYSLOG_PATTERN` is `Beacon(`
- **THEN** start-up continues
