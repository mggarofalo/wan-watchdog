## 1. Watchdog

- [x] 1.1 Fail `_verify_instance` with `instance_mismatch` when the body is JSON but not an object; test `[]`, `"ok"`, `42` and `null` in `selftest.py`, and that a cycle with such a reply reaches `local_fault`

## 2. Docs

- [x] 2.1 Check the docs page that describes `WATCHDOG_VERIFY_INSTANCE` and update it if it lists which bodies fail (`docs/configuration.md` does not; no change needed)
