## 1. Health endpoint

- [ ] 1.1 Send no body on `HEAD`; test that status, headers and `Content-Length` match `GET` and no body arrives
- [ ] 1.2 Compare `/status` tokens with `hmac.compare_digest` on bytes; test right, wrong, header and non-ASCII tokens

## 2. Watchdog

- [ ] 2.1 Flush the outbox on the dry-run path of `reboot_gateway`; test that a queued notice is delivered during a dry-run fault
- [ ] 2.2 Validate `MESH_SYSLOG_PATTERN` in `load_config` when `MESH_SYSLOG_PORT` > 0; test the invalid and the ignored case

## 3. Docs

- [ ] 3.1 Note in `docs/router-mesh.md` that an invalid `MESH_SYSLOG_PATTERN` stops start-up when syslog capture is on
