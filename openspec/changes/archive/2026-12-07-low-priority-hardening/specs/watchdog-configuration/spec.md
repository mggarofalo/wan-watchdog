## ADDED Requirements

### Requirement: Syslog pattern is checked at start-up
When `MESH_SYSLOG_PORT` is greater than 0, start-up SHALL stop with exit status 1 and `MESH_SYSLOG_PATTERN is not a valid regular expression: <error>`, before any probe or server starts, when `MESH_SYSLOG_PATTERN` does not compile. The check SHALL run right after the `MESH_ROUTER_PASSWORD` check and before the other required-setting checks.

#### Scenario: Invalid syslog pattern
- **WHEN** `MESH_SYSLOG_PORT` is 5514 and `MESH_SYSLOG_PATTERN` is `Beacon(`
- **THEN** the process exits with status 1 and prints `MESH_SYSLOG_PATTERN is not a valid regular expression: <error>`, with no traceback

#### Scenario: Pattern ignored without syslog capture
- **WHEN** `MESH_SYSLOG_PORT` is 0 and `MESH_SYSLOG_PATTERN` is `Beacon(`
- **THEN** start-up continues
