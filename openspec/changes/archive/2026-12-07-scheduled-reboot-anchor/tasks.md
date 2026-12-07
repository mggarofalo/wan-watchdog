## 1. Watchdog

- [x] 1.1 Add `schedule_anchor_ts` to `State`; anchor the schedule there in `maybe_scheduled_reboot` and time the schedule from the later of it and `last_reboot_ts`; test first start, a fault-driven reboot right after anchoring, due-from-anchor, a real reboot restarting the schedule, and loading older state

## 2. Docs

- [x] 2.1 Say in `docs/operations.md` ("Reboot and timing behavior") that enabling the schedule does not start the cooldown
