# PromptPacket canary

Public synthetic-only canary/test repository for the copy-and-own **GitHub
Actions** example pipeline from `Spoonsk/promptpacket` (`examples/github-actions/`,
copied from upstream main `23c816d0a8e93ec1bd3ac80dc15a2527628acded`).

The repository started private, but GitHub Actions on private repositories was
blocked by account billing; it was switched to public because it contains only
synthetic redacted data and no real prompts or credentials.

- `.github/workflows/promptpacket-pr-comment.yml` and
  `.github/promptpacket/upsert-pr-comment.py` are copies of the example files,
  adapted only for the provisioned Linux binary path (`PROMPTPACKET_BIN:
  bin/promptpacket`) and upstream-source header note.
- `bin/promptpacket` is a Linux/amd64 static build of the cli at `23c816d0a8e93ec1bd3ac80dc15a2527628acded`.
- All test commits and `refs/notes/promptpacket` notes contain synthetic,
  already-redacted entries only. Never add real prompts or credentials here.

## Verified live runs (2026-12-27)

- PR #1 present log: run `52074947929` created one marker comment
  `8114877260` with the prompt/model table (`present`, 1 entry, criteria
  missing, no verdict).
- PR #1 second commit: run `52075356655` updated the same comment id in place
  (comment count stayed 1, table showed 2 entries).
- PR #2 missing log: run `52075436174` created one comment `8114902570` with
  the explicit **No prompt log attached** notice and `missing` state.

## Live canary checks

PRs on this repository exercise the actual workflow: one marker-identified
comment is created on PR open, updated in place on new commits (same comment
id, no duplicates), and missing/empty-log cases show the explicit notice.
