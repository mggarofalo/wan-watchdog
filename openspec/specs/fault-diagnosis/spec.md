# fault-diagnosis Specification

## Purpose

Defines how one check cycle of the local watchdog gathers evidence and names the fault: the external, local, proxy and outbound probes, how each probe failure is classified, and the verdict table that decides whether the evidence points at the gateway. What the watchdog then does with a verdict is in `gateway-reboot-policy`.

## Requirements

### Requirement: Probes run in a fixed order each cycle
Each cycle SHALL run the probes one after another in this order: external, local (only when `WATCHDOG_LOCAL_URL` is set), proxy (only when `WATCHDOG_PROXY_URL` is set), outbound. Each probe SHALL use `WATCHDOG_PROBE_TIMEOUT` seconds as its timeout. Each probe that ran SHALL be logged as `<name> OK|DOWN <detail>`.

#### Scenario: Proxy not configured
- **WHEN** `WATCHDOG_PROXY_URL` is empty
- **THEN** the cycle runs the external, local and outbound probes and logs three probe lines

### Requirement: HTTP probe requests
Every HTTP probe SHALL send `User-Agent: wan-watchdog/<version>`, `Cache-Control: no-cache` and `Pragma: no-cache`, and SHALL read at most 4096 bytes of the body. The external and proxy probes SHALL append a cache-busting query parameter `_wd=<12 hex characters>`, joined with `&` when the URL already has a query and `?` otherwise. The local probe SHALL NOT add one.

#### Scenario: URL with an existing query
- **WHEN** `WATCHDOG_EXTERNAL_URL` is `https://health.example.net/healthz?src=wd`
- **THEN** the request URL is `https://health.example.net/healthz?src=wd&_wd=` followed by 12 hex characters

#### Scenario: New value each request
- **WHEN** two cycles run
- **THEN** their external requests carry different `_wd` values

### Requirement: Proxy probe uses the virtual host
The proxy probe SHALL send the `Host` header from `WATCHDOG_PROXY_HOST` when it is set, so the reverse proxy routes the request to the health virtual host.

#### Scenario: Host header
- **WHEN** `WATCHDOG_PROXY_URL` is `http://192.168.50.10/healthz` and `WATCHDOG_PROXY_HOST` is `health.example.net`
- **THEN** the proxy probe connects to 192.168.50.10 and sends `Host: health.example.net`

### Requirement: HTTP status classification
An HTTP status SHALL count as a responding origin (probe OK) unless it is an origin-unreachable status (502, 504, 520, 521, 522, 523, 524), which SHALL fail with kind `origin_unreachable`, or an origin-TLS status (525, 526), which SHALL fail with kind `origin_tls`. The two sets SHALL never overlap.

#### Scenario: Application error still proves reachability
- **WHEN** a probe receives HTTP 404, 401 or 500
- **THEN** the probe is OK with detail `HTTP <code> (origin responded)`

#### Scenario: Cloudflare cannot reach the origin
- **WHEN** the external probe receives HTTP 522
- **THEN** it fails with kind `origin_unreachable` and detail `HTTP 522 (origin unreachable)`

#### Scenario: Origin certificate failed
- **WHEN** the external probe receives HTTP 526
- **THEN** it fails with kind `origin_tls`, and its detail says the origin was reached and its TLS failed

### Requirement: Transport failure classification
A probe that gets no HTTP response SHALL fail with a kind that names the cause: `tls` for a certificate or TLS error, `dns` for a name that does not resolve, and `transport` for a refused connection, a timeout or any other socket error.

#### Scenario: Unresolvable name
- **WHEN** the external URL's host does not resolve
- **THEN** the probe fails with kind `dns`

#### Scenario: Timeout
- **WHEN** a probe gets no response within `WATCHDOG_PROBE_TIMEOUT` seconds of 20
- **THEN** it fails with kind `transport`; the detail is `unreachable: timed out` when the connection times out and `timed out after 20s` when the reply stalls after connecting

#### Scenario: Connection refused
- **WHEN** nothing listens at the probed address
- **THEN** the probe fails with kind `transport`

### Requirement: External reply must come from this process
When `WATCHDOG_VERIFY_INSTANCE` is true, an external reply that would otherwise be OK SHALL pass only when its body is a JSON object whose `instance` equals this process's instance ID. A non-JSON body, JSON that is not an object, or a different or missing `instance` SHALL fail with kind `instance_mismatch`. When it is false, the body SHALL NOT be checked.

#### Scenario: Matching instance
- **WHEN** the external probe gets HTTP 200 with `{"instance": "<this process's ID>"}`
- **THEN** the probe is OK with detail `HTTP 200 (instance verified)`

#### Scenario: Another backend answered
- **WHEN** the external probe gets HTTP 200 with `{"instance": "deadbeef"}`
- **THEN** it fails with kind `instance_mismatch`, and the detail names `deadbeef` and the expected ID

#### Scenario: HTML page answered
- **WHEN** the external probe gets HTTP 200 with an HTML body
- **THEN** it fails with kind `instance_mismatch` and a detail saying the body was not JSON

#### Scenario: JSON that is not an object
- **WHEN** the external probe gets HTTP 200 with the body `[]`, `"ok"`, `42` or `null`
- **THEN** it fails with kind `instance_mismatch` and a detail saying the body was JSON but not an object, and the check cycle completes with verdict `local_fault`

### Requirement: Outbound probe falls back to raw TCP
The outbound probe SHALL fetch `WATCHDOG_OUTBOUND_URL`. When that fails for any reason, it SHALL try TCP connections to `1.1.1.1:443` and then `8.8.8.8:53`, each with a timeout of the smaller of `WATCHDOG_PROBE_TIMEOUT` and 10 seconds. The first connection that succeeds SHALL make the probe OK; when all fail, the probe SHALL fail with kind `transport`.

#### Scenario: Certificate problem on this host
- **WHEN** the HTTPS outbound request fails on TLS but `1.1.1.1:443` accepts a TCP connection
- **THEN** the outbound probe is OK and its detail includes the HTTP failure

#### Scenario: Line down
- **WHEN** the HTTP request and both TCP connections fail
- **THEN** the probe fails with kind `transport` and a detail ending `TCP fallbacks also failed`

### Requirement: Verdict for a healthy round trip
When the external probe is OK, the verdict SHALL be `healthy`, whatever the other probes report.

#### Scenario: Proxy down but external fine
- **WHEN** the external probe is OK and the proxy probe fails
- **THEN** the verdict is `healthy`

### Requirement: Special external failures decide the verdict first
When the external probe fails, these SHALL be checked before the other probes, in order: kind `origin_tls` gives `proxy_down`; kind `instance_mismatch` gives `local_fault`; kind `tls` gives `local_fault`; kind `dns` while the outbound probe is OK gives `local_fault`.

#### Scenario: Expired origin certificate
- **WHEN** the external probe fails with HTTP 526 and every other probe is OK
- **THEN** the verdict is `proxy_down`, not `inbound_broken`, and the reason says a gateway reboot cannot fix it

#### Scenario: Wrong backend answered
- **WHEN** the external probe fails with kind `instance_mismatch`
- **THEN** the verdict is `local_fault`

#### Scenario: Resolver problem
- **WHEN** the external probe fails with kind `dns` and the outbound probe is OK
- **THEN** the verdict is `local_fault`

#### Scenario: DNS failure during a real outage
- **WHEN** the external probe fails with kind `dns` and the outbound probe fails
- **THEN** the verdict is `wan_down`

### Requirement: Verdict for other external failures
For any other external failure the verdict SHALL be the first that applies: `app_down` when the local probe ran and failed; `proxy_down` when the proxy probe ran and failed with kind `origin_unreachable` or `transport`; `wan_down` when the outbound probe failed; otherwise `inbound_broken`.

#### Scenario: Container not serving
- **WHEN** the external probe fails with HTTP 522 and the local probe is refused
- **THEN** the verdict is `app_down`

#### Scenario: Reverse proxy down
- **WHEN** the external probe fails with HTTP 522, the local probe is OK and the proxy probe is refused
- **THEN** the verdict is `proxy_down`

#### Scenario: Whole WAN offline
- **WHEN** the external probe fails with HTTP 522, local and proxy are OK, and the outbound probe fails
- **THEN** the verdict is `wan_down`

#### Scenario: Inbound path broken
- **WHEN** the external probe fails with HTTP 522 and local, proxy and outbound are OK
- **THEN** the verdict is `inbound_broken`

#### Scenario: No local or proxy probe configured
- **WHEN** the external probe fails with HTTP 522, local and proxy are not configured, and outbound is OK
- **THEN** the verdict is `inbound_broken`

### Requirement: Only two verdicts implicate the gateway
Only `wan_down` and `inbound_broken` SHALL be reboot-worthy. `healthy`, `app_down`, `proxy_down` and `local_fault` SHALL never lead to a gateway reboot.

#### Scenario: Local fault never reboots
- **WHEN** the verdict is `local_fault` for 50 cycles in a row
- **THEN** no gateway reboot is requested
