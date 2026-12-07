# gateway-client Specification

## Purpose

Defines the client for the AT&T / HUMAX BGW320-500 gateway's web pages (`bgw320.py`): reading status pages without the access code, the session-and-nonce login, the restart request, and the standalone `bgw320.py` command line.

## Requirements

### Requirement: Every request looks like a browser session
The client SHALL send every request to `http://<host>` with a desktop Chrome `User-Agent`, keep the gateway's cookies for the life of the client, and send a `Referer`, defaulting to `http://<host>/cgi-bin/sysinfo.ha`. Form posts SHALL be URL-encoded with `Content-Type: application/x-www-form-urlencoded`.

#### Scenario: Plain page read
- **WHEN** the client fetches `/cgi-bin/broadbandstatistics.ha`
- **THEN** the request carries `Referer: http://<host>/cgi-bin/sysinfo.ha` and any SessionID cookie the gateway set earlier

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

### Requirement: Field values are read from visible page text
The client SHALL strip scripts, styles and tags from a page and read each field as the text line directly after a line that exactly equals the label. It SHALL use the first such label, except on the firewall page, where it SHALL use the last, because that page's menu repeats the labels. A missing field SHALL read as an empty string.

#### Scenario: Help section duplicates
- **WHEN** the system information page lists `Manufacturer` as a field and again as `Manufacturer:` in its help section
- **THEN** the manufacturer reads `HUMAX`

#### Scenario: Menu reuses a label
- **WHEN** the firewall page lists `IP Passthrough` as a menu link before the field
- **THEN** the IP Passthrough value reads `On`, not the next menu link

### Requirement: Status pages need no access code
Without logging in, the client SHALL read: from `/cgi-bin/sysinfo.ha` Manufacturer, Model Number, Serial Number, Software Version, MAC Address, First Use Date, Time Since Last Reboot and Current Date/Time; from `/cgi-bin/broadbandstatistics.ha` Broadband Connection, Broadband IPv4 Address, Gateway IPv4 Address, Line State, PON Link Status, Receive Drops, Receive Errors and Transmit Errors; from `/cgi-bin/firewall.ha` Packet Filter, IP Passthrough, NAT Default Server and Firewall Advanced.

#### Scenario: Model and WAN state
- **WHEN** the client reads the captured BGW320 pages
- **THEN** Model Number is `BGW320-500` and Broadband Connection is `Up`

### Requirement: Uptime parsing
Time Since Last Reboot SHALL be read as whole seconds when it is all digits, as days, hours, minutes and seconds when it has four colon-separated parts, and as base-60 parts for other colon forms. Any other text SHALL give no uptime.

#### Scenario: Four-part uptime
- **WHEN** the page shows `2:03:04:05`
- **THEN** the uptime is 183845 seconds

#### Scenario: Unreadable uptime
- **WHEN** the page shows `unknown`
- **THEN** no uptime is reported

### Requirement: Login with the access code
Login SHALL fail with `no access code provided` when no code is set. It SHALL fetch `/cgi-bin/ippass.ha` twice (the first to get a session cookie). When the page lacks `Access Code Required`, the session SHALL count as logged in. Otherwise it SHALL replay the login form with `hashpassword` set to the MD5 hex of code plus nonce and `password` set to one `*` per code character.

#### Scenario: Correct code
- **WHEN** the login form carries nonce `abc` and the code is `1234567890`
- **THEN** the client posts `hashpassword` = MD5 hex of `1234567890abc` and `password` = `**********` to the form's action, or `/cgi-bin/login.ha` when it has none, with `Referer: http://<host>/cgi-bin/ippass.ha`

#### Scenario: Wrong code
- **WHEN** the reply to the login post still contains `Access Code Required`
- **THEN** the client raises `login rejected — check the device access code`

#### Scenario: Form without a nonce
- **WHEN** the login form has no `nonce` field
- **THEN** the client raises `login form carried no nonce`

#### Scenario: Session reused
- **WHEN** a client that has logged in is asked to log in again
- **THEN** it sends no further requests

### Requirement: Forms are replayed, not rebuilt
When submitting a gateway form, the client SHALL take the first form on the page, its `action`, and every named input with its pre-filled value, including only the first submit button. A page with no form SHALL raise `no <form> found on page`.

#### Scenario: Form with Save and Cancel
- **WHEN** a form has two submit buttons
- **THEN** only the first one's name and value are posted

#### Scenario: Pre-cookie login page
- **WHEN** the client parses the page the gateway returns before a session cookie exists
- **THEN** it raises a gateway error because the page has no form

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

### Requirement: Restart sent without an answer
When the connection is lost after the restart form post was sent (the `connection lost` case), the restart SHALL count as sent without an answer: the client SHALL return instead of raising and SHALL hand the lost-connection error to the caller.

#### Scenario: Gateway hangs up mid-response to the restart post
- **WHEN** the gateway receives the restart form post and closes the connection before or while sending its response
- **THEN** the client returns without raising, reporting `<action> -> connection lost: <error>`, and the restart counts as sent

#### Scenario: Gateway does not answer the restart post in time
- **WHEN** the gateway receives the restart form post and sends nothing before `--timeout` / `WATCHDOG_PROBE_TIMEOUT` expires
- **THEN** the client returns without raising and the restart counts as sent
