## Why

OpenSpec is new to this repository and `openspec/specs/` is empty. Future changes need a written baseline of what the watchdog, the router mesh monitor, the Cloudflare monitor and the release tooling do today, so a change can say exactly which behaviour it alters.

## What Changes

- Add baseline specs that describe the current behaviour of every user-visible or caller-visible part of the repository, verified against the code and tests at commit 08de81c.
- No application code, configuration or documentation changes. The specs describe behaviour as it is, including quirks; suspected bugs are reported in the pull request instead of being specified away.

Out of scope: fixing any behaviour, new features, and the internals of Cloudflare, ntfy, the BGW320 firmware and the ASUS firmware beyond the requests this code sends and the replies it reads.

Gateway reboots: this change cannot make the watchdog request a gateway reboot in any new situation. It changes no code.

State: no field of `/data/state.json` or of the Durable Object `state` record changes. No environment variable is added, renamed or given a new default.

## Capabilities

### New Capabilities

- `watchdog-configuration`: environment variables, their defaults, parsing rules and start-up validation.
- `watchdog-runtime`: command-line modes, start-up, the main loop, graceful stop and the persisted state file.
- `fault-diagnosis`: the four probes, how each failure is classified, and the verdict table.
- `gateway-reboot-policy`: failure streaks, the reboot threshold, cooldown, dry run, post-reboot grace and scheduled reboots.
- `gateway-client`: the BGW320 web client (status pages, login, restart) and the `bgw320.py` command line.
- `health-endpoint`: the `/healthz` and `/status` HTTP endpoints.
- `local-notifications`: incident-scoped, deduplicated ntfy messages with a persistent outbox and retries.
- `router-mesh-monitor`: ASUS AiMesh polling, mesh fault events, alerting and check cadence.
- `router-syslog-capture`: the UDP syslog receiver, daily log files, size cap, retention and pattern counting.
- `cloud-monitor`: the Cloudflare Worker and Durable Object that check the public endpoint and send outage and recovery alerts.
- `container-image`: the Docker image and the Compose template.
- `image-release`: CI checks, release tag validation and image tag promotion.

### Modified Capabilities

None.

## Impact

Adds files under `openspec/` only. No code, API, dependency or deployment changes.
