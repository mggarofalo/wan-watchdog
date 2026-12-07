## Why

Four small defects found in the baseline-spec review, batched because each is a few lines:

1. `HEAD` on the health server returns the JSON body (`do_HEAD` calls `do_GET`). HTTP forbids a body on a `HEAD` reply; a keep-alive client can read the extra bytes as the next response.
2. `/status` compares the supplied token with `!=`, which is not constant-time. The endpoint is internet-reachable through the reverse proxy when `WATCHDOG_STATUS_TOKEN` is set.
3. In dry run, a cycle whose reboot-worthy verdict is at the threshold never flushes the notification outbox: every other `reboot_gateway` path flushes, the dry-run path returns first. Messages queued earlier in the incident (for example `diagnosis:*`) wait until the verdict changes.
4. An invalid `MESH_SYSLOG_PATTERN` raises `re.error` from `SyslogSink.__init__` during start-up, so the watchdog dies with a traceback (and the container restart-loops) instead of the one-line configuration errors used elsewhere.

## What Changes

1. `HEAD` returns the same status and headers as `GET`, with no body.
2. `/status` compares both the `token` query parameter and `X-Status-Token` with `hmac.compare_digest`.
3. The dry-run path in `reboot_gateway` flushes the outbox like every other path.
4. When `MESH_SYSLOG_PORT` is greater than 0, start-up checks that `MESH_SYSLOG_PATTERN` compiles and otherwise exits with status 1 and `MESH_SYSLOG_PATTERN is not a valid regular expression: <error>`.

Out of scope: other health endpoints, token format, what dry run logs, other mesh settings.

Can this make the watchdog request a gateway reboot where it does not today? No. Item 3 only delivers already-queued notifications; dry run still never contacts the gateway.

State file: unchanged. Environment variables: none added or renamed and no default changes; an invalid `MESH_SYSLOG_PATTERN` with syslog capture on now stops start-up with a clear message (it already stopped it with a traceback).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `health-endpoint`: "Unknown paths and methods" (HEAD without body), "Status endpoint authentication" (constant-time compare).
- `gateway-reboot-policy`: "Dry run never sends a restart" flushes the outbox.
- `watchdog-configuration`: adds "Syslog pattern is checked at start-up".

## Impact

`health.py`, `watchdog.py` (`load_config`, `reboot_gateway`), `selftest.py`, `test_notifier.py`, `docs/router-mesh.md`.
