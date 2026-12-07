## MODIFIED Requirements

### Requirement: Status endpoint authentication
When a token is configured, `/status` SHALL accept it from the `token` query parameter or the `X-Status-Token` header, comparing each in constant time. A request with neither matching SHALL get HTTP 403 with `{"error": "forbidden"}`.

#### Scenario: Wrong token
- **WHEN** a client requests `/status?token=wrong`
- **THEN** the reply is HTTP 403 `{"error": "forbidden"}`

#### Scenario: Header token
- **WHEN** a client sends `X-Status-Token` equal to `WATCHDOG_STATUS_TOKEN`
- **THEN** the reply is HTTP 200 with the status document

#### Scenario: Non-ASCII token
- **WHEN** a client requests `/status?token=%C3%A9` and the configured token is ASCII
- **THEN** the reply is HTTP 403 `{"error": "forbidden"}`, not a server error

### Requirement: Unknown paths and methods
Any other `GET` path SHALL return HTTP 404 with `{"error": "not found"}`. `HEAD` SHALL return the same status code and headers as `GET` for the same path, with no body.

#### Scenario: Unknown path
- **WHEN** a client requests `/metrics`
- **THEN** the reply is HTTP 404 `{"error": "not found"}`

#### Scenario: HEAD request
- **WHEN** a client sends `HEAD /healthz`
- **THEN** the status code and headers, including `Content-Length`, match a `GET /healthz`, and no body bytes are sent
