# promptreceipts canary

Private canary/test repository for the copy-and-own **GitHub Actions** example
pipeline from `Spoonsk/promptreceipts` (`examples/github-actions/`, copied from
upstream main `3d62113`).

- `.github/workflows/promptreceipts-pr-comment.yml` and
  `.github/promptreceipts/upsert-pr-comment.py` are copies of the example files,
  adapted only for the provisioned Linux binary path (`PROMPTRECEIPTS_BIN:
  bin/promptreceipts`) and upstream-source header note.
- `bin/promptreceipts` is a Linux/amd64 static build of the cli at `3d62113`.
- All test commits and `refs/notes/promptreceipts` notes contain synthetic,
  already-redacted entries only. Never add real prompts or credentials here.

## Live canary checks

PRs on this repository exercise the actual workflow: one marker-identified
comment is created on PR open, updated in place on new commits (same comment
id, no duplicates), and missing/empty-log cases show the explicit notice.
