## Context

`Gateway._request` (local watchdog, `bgw320.py`) catches `urllib.error.HTTPError` and `URLError`. urllib wraps errors raised while *sending* a request in `URLError`, but errors raised by `getresponse()` and `read()` propagate raw (`http.client.RemoteDisconnected`, `IncompleteRead`, `ConnectionResetError`, `TimeoutError`). The restart post is the one request where the gateway is expected to go away mid-exchange.

## Goals / Non-Goals

**Goals:** no raw transport exception leaves the gateway client; a restart post whose answer is lost is recorded so the cooldown and grace apply.

**Non-Goals:** verifying the reboot by uptime; treating a send-side failure (`unreachable:`) on the restart post as sent.

## Decisions

- **`GatewayConnectionLost(GatewayError)`** (gateway client). `_request` catches `http.client.HTTPException` and `OSError` after the existing `HTTPError`/`URLError` clauses (both are `OSError` subclasses, so order matters) and raises `GatewayConnectionLost("<path> -> connection lost: <exc!r>")`. Every existing `except GatewayError` caller keeps working, so a connection lost on a status read or the login is an ordinary gateway error.
- **`Gateway.reboot()` returns `GatewayConnectionLost | None`** (gateway client). Only the restart post is wrapped; the lost-connection error is returned, not raised. Returning rather than raising a new exception makes the safe outcome the default: a caller that ignores the return value records the restart and gets the cooldown, while a caller that forgot a new `except` clause would have treated the restart as failed and skipped the cooldown (the bug this fixes).
- **`reboot_gateway` records both outcomes the same way** (local watchdog) and logs a warning naming the lost connection. No new state field: the history entry and log are enough, and keeping the state shape avoids any migration.
- **Tests use a real loopback HTTP server** that serves login-free pages and hangs up on the restart post, so the exceptions are the ones urllib/http.client actually raise, not hand-picked mocks.

## Risks / Trade-offs

- A restart post that the gateway received but ignored, then dropped, is now recorded as a reboot → the cooldown blocks the next attempt for `WATCHDOG_MIN_SECONDS_BETWEEN_REBOOTS` (default 21600 s). This is the owner-approved trade (record "probably issued"): a blocked retry logs `FAULT PERSISTS` and notifies, whereas a reboot loop takes the house offline every minute.
- A timeout on the restart post also counts as sent. A gateway that is wedged but still accepts TCP would hit this; the same cooldown trade applies.
