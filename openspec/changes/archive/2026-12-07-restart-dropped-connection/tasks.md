## 1. Gateway client

- [x] 1.1 Add `GatewayConnectionLost` and map response-side transport errors in `Gateway._request` to `<path> -> connection lost: <error>`; test with a loopback fake gateway that hangs up before answering, sends a truncated body, and never answers (`test_gateway.py`)
- [x] 1.2 Make `Gateway.reboot()` return the lost-connection error when the restart post's answer is lost, still raising for losses during login or the restart page fetch; test both against the fake gateway
- [x] 1.3 Make `bgw320.py reboot` print the "restart sent; the gateway dropped the connection" line and exit 0; test it

## 2. Watchdog

- [x] 2.1 Record a restart sent without an answer in `reboot_gateway` and log the warning; test that the next attempt is blocked by the cooldown and queues `cooldown`
- [x] 2.2 Add `test_gateway` to `selftest.py` and the `Dockerfile` `COPY` line

## 3. Docs

- [x] 3.1 Describe the dropped-connection case in `docs/operations.md` ("Reboot and timing behavior")

## 4. Owner check

- [ ] 4.1 Manual check by the owner (not run by agents): after the next real fault-driven or `bgw320.py reboot --yes` restart, confirm the log shows either `restart sent; waiting` or the dropped-connection warning, and that no second restart follows within the cooldown. Also note the HTTP status the gateway returns to the restart post (a 3xx redirect would mean urllib follows it, and a failed follow-up would count the restart as failed)
