## 1. Baseline specs

- [x] 1.1 Read every source file, test and guide at commit 08de81c and write one delta spec per capability listed in the proposal; verified by `openspec validate baseline-specs --strict` passing.
- [x] 1.2 Confirm the specs describe passing behaviour; verified by `python3 selftest.py --offline` reporting `ALL PASS` on this branch.

## Workflow follow-up

- Archive with `openspec archive baseline-specs -y` on this branch, so the specs land in `openspec/specs/` in the same pull request.
