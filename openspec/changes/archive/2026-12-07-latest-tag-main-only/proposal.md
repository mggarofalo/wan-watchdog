## Why

The publish workflow runs on pushes to every branch and moves the `latest` image tag on every push event, so any feature-branch push (even a docs-only one) republishes `ghcr.io/mggarofalo/wan-watchdog:latest` with unreviewed code. Anyone pulling `latest` can get a development build.

## What Changes

- `latest` moves only on a push to `main`. Feature-branch pushes keep their branch-name and `sha-<commit>` tags and no longer touch `latest`.
- Version-tag pushes no longer move `latest` either. A release is tagged on a commit already merged to `main` ("Cut a release" in `docs/development.md`), so `latest` already points at it; letting tags move it would let a prerelease or an older patch tag move `latest` backwards.
- The decision moves from a workflow expression into `.github/image_tags.py` (which already decides `stable`), so it is covered by the offline tests.
- `docs/development.md` ("Image tags") and `docs/operations.md` describe the new policy.

- Pushes to `main` publish in their own concurrency group, so a later branch or tag build cannot replace a pending `main` build and leave `latest` stale.

Out of scope: `stable`, version and `sha-` tags, and which branches build at all.

Can this make the watchdog request a gateway reboot where it does not today? No; only CI tagging changes.

State: neither the state file nor the Durable Object state changes.

Environment variables: none added, renamed or given a new default. (The workflow reads GitHub's own `GITHUB_EVENT_NAME`.)

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `image-release`: "Registry tag policy" moves `latest` only on pushes to `main`; "Publishing is serialised" gives `main` pushes their own group.

## Impact

`.github/workflows/publish.yml`, `.github/image_tags.py`, `test_notifier.py` (`ReleasePolicyTests`), `docs/development.md`, `docs/operations.md`.
