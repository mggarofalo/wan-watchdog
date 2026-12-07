## MODIFIED Requirements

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
