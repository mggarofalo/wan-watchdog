## Why

The BGW320 drops the connection as it goes down. When that drop lands while the client is reading the response to the restart post, `http.client` raises `RemoteDisconnected`, `ConnectionResetError`, `IncompleteRead` or `TimeoutError`, and urllib passes these through unwrapped. They escape `Gateway.reboot()` and `reboot_gateway()`, so a restart that was actually sent is never recorded: no cooldown, no post-reboot grace, and the next cycle 60 seconds later sends another restart.

## What Changes

- The gateway client turns every transport error raised while reading a response into a gateway error `<path> -> connection lost: <error>`, so no raw `http.client` or socket exception leaves the client.
- A restart whose connection drops or times out after the restart post was sent counts as sent. `Gateway.reboot()` returns instead of raising, and tells the caller the gateway did not answer.
- The watchdog records such a restart exactly like an answered one (last reboot time, count, reason, history, failure count reset, `WATCHDOG_POST_REBOOT_GRACE` wait), so the cooldown applies, and logs that the gateway dropped the connection after the request was sent.
- `bgw320.py reboot` prints that the restart was sent and the gateway dropped the connection, and exits 0.

Out of scope: a connection that fails while the restart post is still being sent (urllib reports it as `unreachable:`) stays a failed restart and is not recorded; confirming the reboot through the gateway's uptime; any change to verdicts, thresholds or the cooldown length.

Can this make the watchdog request a reboot where it does not today? No. It only records restarts that were already sent, which makes the cooldown block *more* restarts, not fewer. A connection lost before the restart post (login or restart page fetch) is still a failed attempt.

State file: no field is added or renamed. State written by the previous release loads unchanged.

Environment variables: none added, renamed or given a new default.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `gateway-client`: "Gateway errors are reported as one error type" gains the connection-lost case; "Restart request" counts a connection dropped after the post as sent; "Standalone command line" reports it.
- `gateway-reboot-policy`: "Recording a sent restart" applies to a restart whose connection dropped after the post was sent.

## Impact

`bgw320.py` (`Gateway._request`, `Gateway.reboot`, CLI), `watchdog.py` (`reboot_gateway`), a new offline test file `test_gateway.py` with a fake gateway that hangs up mid-response (added to `selftest.py` and the `Dockerfile` `COPY` line), and `docs/operations.md`.
