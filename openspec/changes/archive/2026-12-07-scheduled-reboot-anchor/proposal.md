## Why

With `WATCHDOG_SCHEDULED_REBOOT_DAYS` greater than 0 and no recorded reboot, `maybe_scheduled_reboot` anchors the schedule by writing `last_reboot_ts = now`. `reboot_gateway` reads the same field for the cooldown, so for `WATCHDOG_MIN_SECONDS_BETWEEN_REBOOTS` (default 21600 s) after the schedule is first enabled a genuine `inbound_broken` or `wan_down` at the threshold is refused with `FAULT PERSISTS` and a `cooldown` notice, although no reboot ever happened. `/status` also reports the anchor as the last reboot.

## What Changes

- The schedule's starting point is stored in a new state field, `schedule_anchor_ts`, instead of `last_reboot_ts`.
- A scheduled reboot is due once `N` days have passed since the later of the last recorded reboot and the anchor, so a real reboot (fault-driven or scheduled) still restarts the schedule's clock.
- `last_reboot_ts`, the cooldown and `/status` reflect only reboots that were actually sent.
- `docs/operations.md` says enabling the schedule does not start the cooldown.

Out of scope: whether a *real* scheduled reboot should share the fault-recovery cooldown (it still does), the scheduled-reboot interval, and `/status` fields.

Can this make the watchdog request a gateway reboot where it does not today? Yes, deliberately and narrowly: a fault-driven reboot that reaches `WATCHDOG_FAILURES_BEFORE_REBOOT` within `WATCHDOG_MIN_SECONDS_BETWEEN_REBOOTS` of the schedule being first enabled is now sent instead of blocked. The verdicts and threshold that lead to it are unchanged; it was blocked only by a reboot that never happened.

State file: adds `schedule_anchor_ts` (float, default 0). State written by the previous release loads with it at 0 (tolerant loading). If that state already holds an anchor in `last_reboot_ts`, it cannot be told apart from a real reboot, so it keeps acting as one: it continues to time the schedule and blocks fault-driven reboots until its cooldown runs out, at most `WATCHDOG_MIN_SECONDS_BETWEEN_REBOOTS` after the upgrade's anchor time. Rolling back to the previous release ignores the new key.

Environment variables: none added, renamed or given a new default.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `gateway-reboot-policy`: "Scheduled reboots" anchors the schedule in its own field.

## Impact

`watchdog.py` (`State`, `maybe_scheduled_reboot`), `test_notifier.py`, `docs/operations.md`.
