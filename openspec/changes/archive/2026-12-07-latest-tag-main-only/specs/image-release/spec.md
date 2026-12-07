## MODIFIED Requirements

### Requirement: Registry tag policy
Builds pushed to `ghcr.io/mggarofalo/wan-watchdog` SHALL get `sha-<short commit>`, the branch name on branch pushes, the full version (for example `1.4.0-rc.0`) on version tags, and `X.Y` and `X` on final versions only (no `X` for `v0.*`). Only a push to `main` SHALL move `latest`. `stable` SHALL move only on a push of a final `vX.Y.0` tag. Manual dispatch SHALL move neither.

#### Scenario: Minor release
- **WHEN** tag `v1.3.0` matching the application version is pushed
- **THEN** the image is tagged `1.3.0`, `1.3`, `1` and `stable`, and `latest` is not moved

#### Scenario: Patch release
- **WHEN** tag `v1.3.1` is pushed
- **THEN** `stable` and `latest` are not moved

#### Scenario: Prerelease
- **WHEN** tag `v1.4.0-rc.0` is pushed
- **THEN** `stable` and `latest` are not moved

#### Scenario: Development branch push
- **WHEN** a commit is pushed to a feature branch
- **THEN** the image is tagged with the branch name and `sha-<commit>`, and neither `latest` nor `stable` is moved

#### Scenario: Push to main
- **WHEN** a commit is pushed to `main`, for example by a squash-merge
- **THEN** the image is tagged `main`, `sha-<commit>` and `latest`, and `stable` is not moved

### Requirement: Publishing is serialised
Pushes to `main` SHALL publish in their own concurrency group, and every other publishing build SHALL share a second group. A running publish job SHALL NOT be cancelled. Only a newer push to `main` SHALL replace a pending `main` publish, so `latest` reflects the last successful `main` push build.

#### Scenario: Two pushes close together
- **WHEN** two branches are pushed seconds apart
- **THEN** their publish jobs run one after the other

#### Scenario: Branch push while a main build waits
- **WHEN** a `main` publish is pending behind a running branch build and another branch or a version tag is pushed
- **THEN** the pending `main` publish still runs and moves `latest`
