## 1. Release tooling

- [ ] 1.1 Add `moves_latest(event, ref)` to `.github/image_tags.py`, print `latest=true|false`, and use it in `publish.yml` instead of the push-event expression; test main push, feature-branch push, tag push, pull request and manual dispatch in `ReleasePolicyTests`

## 2. Docs

- [ ] 2.1 Update "Image tags" in `docs/development.md` and the `latest` sentence in `docs/operations.md`

## 3. Owner check

- [ ] 3.1 Manual check by the owner (not run by agents): after this merges, confirm in GHCR that `latest` points at the `main` merge commit's image and that a later feature-branch push leaves it there
