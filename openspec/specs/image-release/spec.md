# image-release Specification

## Purpose

Defines the GitHub Actions checks and the image publishing policy: which tests gate a build, how release tags are validated against the application version, which registry tags each build gets, and how the Cloudflare monitor is tested. The Cloudflare monitor is never deployed by CI.

## Requirements

### Requirement: Python checks gate every image build
On every push to any branch, every `v*` tag push, every pull request to `main` and manual dispatch, a `test` job SHALL byte-compile the repository and run `python selftest.py --offline` on Python 3.12. The image build SHALL run only after `test` passes.

#### Scenario: Failing self-test
- **WHEN** `selftest.py --offline` reports a failure on a pull request
- **THEN** the `test` check fails and no image is built

### Requirement: Multi-architecture build
The build SHALL produce `linux/amd64` and `linux/arm64` images with provenance and an SBOM. Pull request builds SHALL build without logging in to or pushing to the registry.

#### Scenario: Pull request
- **WHEN** a pull request to `main` builds
- **THEN** both architectures are built and nothing is published

### Requirement: Release tags must match the application version
For a tag ref, the build SHALL fail unless the tag is `v` followed by a semantic version (major, minor and patch without leading zeros, with an optional prerelease) that equals the application version in `health.py`. A numeric prerelease identifier with a leading zero SHALL also fail.

#### Scenario: Tag ahead of the code
- **WHEN** tag `v1.3.0` is pushed while the application version is `1.2.1`
- **THEN** the build fails before publishing

#### Scenario: Malformed tags
- **WHEN** a tag such as `v1.1`, `v01.1.0` or `v1.1.0-01` is pushed
- **THEN** the build fails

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

### Requirement: Published image smoke test
After pushing, CI SHALL run the `sha-<commit>` image with `--once` and no configuration, and fail unless the output contains `WATCHDOG_EXTERNAL_URL is required`.

#### Scenario: Entrypoint broken
- **WHEN** the image crashes on start for an unrelated reason
- **THEN** the smoke test fails the build

### Requirement: Cloudflare monitor checks
Pushes and pull requests to `main` that touch `cloud-monitor/` or its workflow, and manual dispatch, SHALL run `npm ci`, `npm test` and `npm run test:runtime` in `cloud-monitor/` on Node.js 24. CI SHALL NOT deploy the Worker.

#### Scenario: Python-only pull request
- **WHEN** a pull request changes only `watchdog.py`
- **THEN** the cloud monitor workflow does not run
