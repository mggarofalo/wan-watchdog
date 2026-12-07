## Why

With `WATCHDOG_VERIFY_INSTANCE` true, `_verify_instance` calls `.get("instance")` on whatever `json.loads` returns and catches only `ValueError`. A 200 reply whose body is valid JSON but not an object (`[]`, `"ok"`, `42`, `null`) raises `AttributeError`, which escapes `http_probe` and `run_cycle`. The loop logs `unhandled error in check cycle` and the cycle is lost: no verdict, no failure count, no notification.

## What Changes

- A body that parses as JSON but is not an object fails the external probe with kind `instance_mismatch` and a detail saying the body was JSON but not an object, just as a non-JSON body does. The verdict follows the existing rules (`local_fault`).

Out of scope: other probe kinds, the instance ID format, and how `instance_mismatch` maps to verdicts.

Can this make the watchdog request a gateway reboot where it does not today? No. `instance_mismatch` leads to `local_fault`, which is never reboot-eligible. The cycle now counts toward that verdict's streak instead of being lost.

State file: unchanged. Environment variables: none added, renamed or given a new default.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `fault-diagnosis`: "External reply must come from this process" covers JSON that is not an object.

## Impact

`watchdog.py` (`_verify_instance`), `selftest.py` (`test_instance_verification`).
