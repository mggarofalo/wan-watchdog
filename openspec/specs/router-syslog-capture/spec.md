# router-syslog-capture Specification

## Purpose

Defines the UDP syslog receiver that keeps the ASUS router's log outside the router: one size-capped file per local day under the data volume, retention pruning, an optional sender allow list, and counting of lines that match the beacon-failure pattern. The router's own buffer holds well under an hour while the fault is active, so this is the record of how an incident started.

## Requirements

### Requirement: Receiver binds at start-up
When `MESH_SYSLOG_PORT` is not 0, loop mode SHALL bind UDP `0.0.0.0:<MESH_SYSLOG_PORT>` before the first check cycle. A failure to bind SHALL stop start-up rather than fail later. `--once`, `--test` and `--mesh-test` SHALL NOT bind the port.

#### Scenario: Port in use
- **WHEN** another process already holds UDP port 5514 and the watchdog starts in loop mode with `MESH_SYSLOG_PORT` 5514
- **THEN** start-up fails with the bind error

### Requirement: One bad datagram does not stop logging
The receiver SHALL read datagrams of up to 8192 bytes. An error while recording one message SHALL be logged and the receiver SHALL carry on with the next.

#### Scenario: Recording error
- **WHEN** writing one message raises an error
- **THEN** the error is logged and later messages are still written

### Requirement: Sender allow list
When `MESH_SYSLOG_ALLOWED_SOURCES` lists comma-separated addresses, messages from any other sender SHALL be dropped, not counted and not written. The first dropped message from each sender SHALL be logged as a warning naming the sender. An empty list SHALL accept every sender.

#### Scenario: Unknown sender
- **WHEN** the allow list is `192.168.1.1` and two messages arrive from `192.168.1.50`
- **THEN** neither is written, and one warning names `192.168.1.50`

### Requirement: Line format
Each message SHALL have a leading `<PRI>` tag removed, outer whitespace trimmed and newlines replaced by spaces. An empty result SHALL be dropped. The line written SHALL be `<receive time, local ISO 8601 with offset, seconds> <sender address> <text>`.

#### Scenario: Kernel line
- **WHEN** `<6>Nov  2 07:44:22 kernel: hello` arrives from `192.168.1.1`
- **THEN** the file gets a line ending `192.168.1.1 Nov  2 07:44:22 kernel: hello` with no `<6>`, starting with the receive time

### Requirement: One file per local day
Lines SHALL be appended to `<MESH_LOG_DIR>/router-<YYYY-MM-DD>.log`, named for the local date when the message arrived, creating the directory if needed. Each line SHALL be flushed as it is written.

#### Scenario: Midnight
- **WHEN** a message arrives at 00:00:05 local time
- **THEN** it goes into the new day's file

### Requirement: Daily size cap
A day's file SHALL stop growing when the next line would take it past `MESH_LOG_MAX_MB_PER_DAY` MiB, counting any size the file had before the watchdog started. At that point the receiver SHALL write one marker line `<time> wan-watchdog daily cap of <bytes> bytes reached; dropping until midnight` and drop later lines that day, counting them. Pattern counting SHALL continue past the cap.

#### Scenario: Cap reached
- **WHEN** the day's file reaches its cap and 500 more messages arrive
- **THEN** the file holds exactly one cap marker, `dropped_today` is above 0, and matching lines among the 500 still count toward the pattern alert

### Requirement: Retention
When the receiver opens a new day's file, including the first file after start-up, it SHALL delete `router-*.log` files dated earlier than today minus `MESH_LOG_RETENTION_DAYS` (default 30). A value of 0 SHALL keep every file.

#### Scenario: Old files pruned
- **WHEN** retention is 30 days and the first message of 2026-10-31 arrives
- **THEN** `router-2026-09-01.log` is deleted and `router-2026-10-30.log` is kept

### Requirement: Pattern counting window
Each accepted message whose text matches the `MESH_SYSLOG_PATTERN` regular expression SHALL be counted with its receive time. Counts older than 300 seconds SHALL be discarded. An empty pattern SHALL count nothing.

#### Scenario: Window expires
- **WHEN** 10 matching lines arrive and 400 seconds pass with no more
- **THEN** the count for the last 5 minutes is 0

### Requirement: Receiver counters
The receiver SHALL keep the number of messages accepted, the time of the last one, and the number dropped today by the size cap, and report them in the mesh summary as `received`, `last_message_ts` and `dropped_today`.

#### Scenario: Counters in status
- **WHEN** the router has sent 120 messages and none were dropped
- **THEN** the mesh summary's syslog section shows `received` 120 and `dropped_today` 0
