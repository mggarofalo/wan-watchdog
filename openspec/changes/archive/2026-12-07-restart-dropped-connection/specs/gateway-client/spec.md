## MODIFIED Requirements

### Requirement: Gateway errors are reported as one error type
An HTTP error status SHALL raise a gateway error `<path> -> HTTP <code>`. A failure to connect SHALL raise a gateway error `<path> -> unreachable: <reason>`. Any other transport error while reading the response, such as the gateway closing the connection, resetting it, sending a truncated body or not answering within the timeout, SHALL raise a gateway error `<path> -> connection lost: <error>`. No other exception type SHALL leave a client request.

#### Scenario: Gateway refuses a request
- **WHEN** the gateway answers `/cgi-bin/restart.ha` with HTTP 400
- **THEN** the client raises a gateway error `/cgi-bin/restart.ha -> HTTP 400`

#### Scenario: Gateway off the network
- **WHEN** nothing answers at the gateway address
- **THEN** the client raises a gateway error starting `<path> -> unreachable:`

#### Scenario: Gateway hangs up before answering
- **WHEN** the gateway accepts a request for `/cgi-bin/sysinfo.ha` and closes the connection without sending a response
- **THEN** the client raises a gateway error starting `/cgi-bin/sysinfo.ha -> connection lost:`

### Requirement: Restart request
A restart SHALL log in, fetch `/cgi-bin/restart.ha`, raise `session expired before restart could be sent` when that page asks for the access code, and otherwise post the page's form to its action, or `/cgi-bin/restart.ha` when it has none, with `Referer: http://<host>/cgi-bin/restart.ha`. Returning without an error SHALL count as accepted.

#### Scenario: Restart accepted
- **WHEN** the restart form post returns without an HTTP or connection error
- **THEN** the restart counts as accepted

#### Scenario: Gateway hangs up on the restart page fetch
- **WHEN** the gateway closes the connection while answering the GET of `/cgi-bin/restart.ha`
- **THEN** the client raises a gateway error `/cgi-bin/restart.ha -> connection lost: <error>` and no restart counts as sent

### Requirement: Standalone command line
`python3 bgw320.py {status|login|reboot}` SHALL accept `--host` (default `192.168.1.254`), `--code`, `--timeout` (default 15 seconds) and `--yes`. It SHALL NOT read the watchdog's environment variables. A gateway error SHALL print `error: <message>` to standard error and exit with status 2. A restart sent without an answer SHALL count as success.

#### Scenario: Status
- **WHEN** the owner runs `bgw320.py status --host 192.168.1.254`
- **THEN** it prints the manufacturer, model and firmware, the uptime as `<d>d <h>h <m>m (<s>s)`, the gateway time, and every broadband and firewall field, and exits with status 0

#### Scenario: Login check
- **WHEN** the owner runs `bgw320.py login --code <code>` with a correct code
- **THEN** it prints `login OK — access code accepted` and exits with status 0

#### Scenario: Reboot needs confirmation
- **WHEN** the owner runs `bgw320.py reboot --code <code>` without `--yes` and answers anything other than `y` or `yes`
- **THEN** it prints the current uptime, then `aborted`, and exits with status 1 without restarting

#### Scenario: Confirmed reboot
- **WHEN** the owner runs `bgw320.py reboot --code <code> --yes`
- **THEN** it sends the restart, prints `restart command accepted — gateway is going down` and exits with status 0

#### Scenario: Missing code
- **WHEN** the owner runs `bgw320.py login` without `--code`
- **THEN** it prints `error: no access code provided` and exits with status 2

#### Scenario: Confirmed reboot, connection dropped
- **WHEN** the owner runs `bgw320.py reboot --code <code> --yes` and the gateway drops the connection after the restart post was sent
- **THEN** it prints `restart sent; the gateway dropped the connection (<action> -> connection lost: <error>) — it is probably going down` and exits with status 0

## ADDED Requirements

### Requirement: Restart sent without an answer
When the connection is lost after the restart form post was sent (the `connection lost` case), the restart SHALL count as sent without an answer: the client SHALL return instead of raising and SHALL hand the lost-connection error to the caller.

#### Scenario: Gateway hangs up mid-response to the restart post
- **WHEN** the gateway receives the restart form post and closes the connection before or while sending its response
- **THEN** the client returns without raising, reporting `<action> -> connection lost: <error>`, and the restart counts as sent

#### Scenario: Gateway does not answer the restart post in time
- **WHEN** the gateway receives the restart form post and sends nothing before `--timeout` / `WATCHDOG_PROBE_TIMEOUT` expires
- **THEN** the client returns without raising and the restart counts as sent
