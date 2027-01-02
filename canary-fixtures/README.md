# Canary synthetic fixtures

Canonical, **synthetic-only** fixtures for the live canary target repositories
and the follow-up CLI feature matrix (issue #101 and issue #102).

- **Synthetic marker data only.** Every prompt, model, session, token and
  secret marker here is invented for the canary ("Synthetic", "fake",
  "CANARY-FIXTURE", `CANARY-CAPTURE`, `CANARYRULE_`, `sk-CORPUSfake...`
  markers and `example.invalid` references). Never commit a real prompt,
  credential or personal value; if a real shape is needed, reproduce it with a
  synthetic marker value.
- **Mirrored to the canary targets.** The live canary expects the target
  repositories (`Spoonsk/promptpacket-canary` and
  `gastjosephj/Testing/basic-bio-page`) to carry an exact LF-normalized mirror
  of this tree under `canary-fixtures/` (every file, same relative path). The
  drift preflight in `canary/canary.py` fails loudly (`STALE CANARY TARGET`)
  when a target file is missing or stale. Refresh the mirror together with the
  copied example pipelines and pinned binaries as described in
  [`docs/canary.md`](../../docs/canary.md#refreshing-the-canary-target-copies).
- **Consumers:** the live canary (`canary/canary.py`) loads the note fixtures
  for its present-log PR scenarios (`notes/pr-present.json`,
  `notes/second-commit.json`); issue #102 consumes the whole tree for the CLI
  feature matrix (capture providers, review-table display limits, rules/corpus,
  org policy, orchestrator opt-in and adversarial inertness).
- **Timestamps are runtime-safe.** Note fixtures carry fixed valid RFC 3339 UTC
  timestamps so the binary consumes them as-is, and `canary.py` rewrites note
  entry timestamps to a recent runtime timestamp before attaching them to a
  canary commit. Capture fixtures use the placeholders `@NOW_ISO@`,
  `@NOW_MS@` and `@REPO_ROOT@`, rewritten at runtime by
  [`capture/build_capture_fixtures.py`](capture/build_capture_fixtures.py)
  (Python 3 standard library only), so nothing ages out of the stale attach
  window.

## Files

### `notes/` — note-container entries (`{"entries":[...]}`)

| File | Purpose | Consumer |
| --- | --- | --- |
| `pr-present.json` | Two `promptpacket-log/0.2` entries: a human prompt with a multi-line prompt (`\n` in the prompt plus a literal `<br>` text marker that must stay escaped as `&lt;br&gt;` data) and a `promptOrigin: "orchestrator"` entry with synthetic `conversation.parentId` (`opencode/ses_canary2` parent `ses_canary1`). Markers: `CANARY-FIXTURE-MULTILINE-HUMAN-LINE-1..3`, `CANARY-FIXTURE-LITERAL-BR`, `CANARY-FIXTURE-ORCHESTRATOR`. | Live canary present-log PR (`<br>` line-break + conditional `Origin` column assertions); #102 review-table rendering. |
| `second-commit.json` | One `promptpacket-log/0.2` entry (`CANARY-FIXTURE-SECOND-COMMIT`) in the same synthetic conversation for the same-PR second-commit update (in-place comment update, no duplicate comment, both entries visible). | Live canary second-commit scenario; #102. |
| `long-reasoning.json` | Entry with a long multi-line synthetic `reasoningTail` between `CANARY-FIXTURE-LONG-REASONING-START` and `CANARY-FIXTURE-LONG-REASONING-END` (start is outside the default table/list display budgets; end survives). | #102 review-table display-limit assertions (table floor/ceiling/scale, list length); render-truncation checks. |

### `config/` — orchestrator opt-in

| File | Purpose | Consumer |
| --- | --- | --- |
| `orchestrator-opt-in.promptpacket.json` | `.promptpacket.json`-shaped repo config with `settings.orchestratorPromptCapture: true` and `orchestratorCaptureRules` matching the synthetic OpenCode direct-child session `ses_canary_orch_child`. | #102 capture opt-in scenario (and the OpenCode capture fixture child session). |
| `orchestrator-local-session.txt` | Note (not committed) showing the local exact-session mirror `git config --local --add promptpacket.captureOrchestratorSession opencode/ses_canary_orch_child`. | #102 local-rule activation scenario. |

### `capture/` — synthetic capture-provider fixtures

OpenCode and Copilot CLI store sessions in SQLite databases, so their
canonical fixtures are text seeds plus the builder script; Claude Code is
JSONL text. The builder materialises a runnable tree:

```bash
python3 canary/fixtures/capture/build_capture_fixtures.py \
  --out /tmp/canary-capture --repo-root /tmp/canary-repo
```

| Path | Purpose | How #102 consumes it |
| --- | --- | --- |
| `build_capture_fixtures.py` | Python 3 stdlib builder rewriting `@REPO_ROOT@`, `@NOW_ISO@` and `@NOW_MS@` placeholders and writing the SQLite databases/JSONL files. | Run once per matrix run against the temporary repository root. |
| `opencode/seed.json` | Human session `ses_canary_capture` (marker `CANARY-CAPTURE-OPENCODE`, fake key `sk-CORPUSfakeCORPUSfake`) and direct-child session `ses_canary_orch_child` (`CANARY-CAPTURE-OPENCODE-ORCH`, fake token `ghp_CORPUSfakeCORPUSfakeCORPUSfake`). | Builds `opencode/opencode.db`; point `OPENCODE_DB` at it (plus the `config/orchestrator-opt-in.promptpacket.json` fixture for the orchestrator opt-in). |
| `opencode/malformed.txt` | Non-SQLite corrupt database content. | Copy over `opencode.db` to assert the provider's unreadable/unsupported schema failure. |
| `copilot-cli/seed.json` | Copilot CLI session-store rows (`sessions`, `turns`, `session_files`, `assistant_usage_events`) with markers `CANARY-CAPTURE-COPILOTCLI`, `CANARY-CAPTURE-COPILOTCLI-SECOND`, reasoning tail marker and fake key `sk-CORPUSfakeCORPUSfake`, plus the matching `session-state/<id>/events.jsonl`. | Builds `copilot-cli/session-store.db` and `copilot-cli/session-state/<id>/events.jsonl`; set local git config `promptpacket.copilotcliUserDataDir` to the built `copilot-cli/` directory. |
| `copilot-cli/malformed-events.jsonl` | Events stream with one malformed JSONL line for the tolerant-events path. | Built as `copilot-cli-malformed/session-state/<id>/events.jsonl`; copy next to a copy of the store to exercise the events warning path. |
| `claudecode/session.jsonl` | Claude Code transcript template (session `ses_canary_claude_001`, marker `CANARY-CAPTURE-CLAUDECODE`, reasoning marker, fake key `sk-CORPUSfakeCORPUSfake`, `cwd` placeholder). | Built as `claudecode/projects/<encoded-repo-root>/ses_canary_claude_001.jsonl`; set local git config `promptpacket.claudecodeUserDataDir` to the built `claudecode/` directory. |
| `claudecode/malformed.jsonl` | Transcript with a malformed JSONL record on a second line (fail-loud structure check). | Built as `claudecode-malformed/projects/<encoded-repo-root>/ses_canary_claude_malformed.jsonl`; set local git config `promptpacket.claudecodeUserDataDir` to the built `claudecode-malformed/` directory to assert no prompts are captured and the warning is value-free. |

All capture fixtures are synthetic marker data only; never replace them with
real session transcripts or real provider keys.

### `rules/` — custom rules, corpus and org policy fixtures

| File | Purpose | Consumer |
| --- | --- | --- |
| `repo-rules.json` | Valid `promptpacket-rules/0.1` rules file with the synthetic low-entropy rule `canary-rule-low-entropy-token` (`CANARYRULE_[A-Za-z0-9]{12,}` -> `token`). Copy as `.promptpacket-rules.json` to make it the repo layer. | #102 `rules test`/corpus scenarios. |
| `rules-samples.txt` | One-prompt-per-line sample file containing the low-entropy `CANARYRULE_FAKEAAAAAAAA`, a higher-entropy `CANARYRULE_FAKE1234567890AZ` and a clean line. | `promptpacket rules test repo-rules.json rules-samples.txt`. |
| `corpus-pass.json` | Valid corpus file (same format as `docs/examples/org-redaction-corpus-example.json`): a rule-only low-entropy token case, a built-in api-key case and a near-miss uuid case. Passes when the repo rules fixture is installed as `.promptpacket-rules.json`; the near-miss is acceptable-loss. | `promptpacket rules test --corpus corpus-pass.json` (expected exit 0). |
| `corpus-fail.json` | Valid corpus file with one intentionally unsatisfiable secret-bearing case (`CANARYRULEMISS_FAKEAAAAAAAA`, no matching built-in or repo rule) to prove the corpus gate exits non-zero. Never weaken it to pass. | `promptpacket rules test --corpus corpus-fail.json` (expected exit 1). |
| `org-policy.json` | Valid `promptpacket-policy/0.1` policy file forcing `orchestratorPromptCapture` off (`{"forced": false}`) and bounding `reasoningTailLength` (`min` 180, `max` 2000). | #102 org policy precedence scenario. Org-only rules stay in `Spoonsk/promptpacket-canary-org-rules` (`rules.json`); this is not moved there. |

### `adversarial/` — adversarial packet fixture

- `adversarial-packet.json` is an exact copy of
  [`internal/reviewtable/testdata/adversarial-packet.json`](../../internal/reviewtable/testdata/adversarial-packet.json)
  (synthetic note container carrying prompt-injection text as inert data). #102
  uses it to prove the fixture stays inert data through the CLI read/render
  path; never weaken the canonical adversarial tests.

## CLI feature matrix usage (issue #102)

[`canary/cli_matrix.py`](../cli_matrix.py) is the live offline consumer of this
whole tree. It runs the built binary against throwaway repositories and local
bare remotes inside one temporary directory (no network, no secrets):

```bash
go build -trimpath -o dist/promptpacket ./cmd/promptpacket
PROMPTPACKET_BIN=dist/promptpacket python3 canary/cli_matrix.py
```

Exact command/usage details the matrix relies on (all documented product
commands, no fixture-specific product behavior):

- **Capture providers:** materialise with
  `python3 canary/fixtures/capture/build_capture_fixtures.py --out <dir> --repo-root <temp-repo>`
  (runtime `@NOW_ISO@`/`@NOW_MS@`; never fixed timestamps). Point
  `OPENCODE_DB` at `<dir>/opencode/opencode.db`, and set local git config
  `promptpacket.copilotcliUserDataDir` to `<dir>/copilot-cli` and
  `promptpacket.claudecodeUserDataDir` to `<dir>/claudecode`, then run
  `promptpacket capture --json` (entries land in
  `<common-git-dir>/promptpacket/pending.json`). Malformed cases: copy
  `capture/opencode/malformed.txt` over `opencode.db`; copy the
  `copilot-cli/` tree and replace
  `session-state/<id>/events.jsonl` with `capture/copilot-cli/malformed-events.jsonl`;
  point `promptpacket.claudecodeUserDataDir` at the builder's
  `claudecode-malformed/` tree. All are safe/fail-loud warnings (exit 0) with
  zero raw prompt/secret output.
- **Orchestrator opt-in:** copy
  `config/orchestrator-opt-in.promptpacket.json` to `.promptpacket.json` before
  `promptpacket init --no-review-skill --accept-public-repo <basename>`; the
  alternate local rule path is
  `git config --local --add promptpacket.captureOrchestratorSession opencode/ses_canary_orch_child`
  with `settings.orchestratorPromptCapture: true`. With no opt-in, default
  capture/hook attach excludes the direct child with a count plus
  `source/id` warning only.
- **Rules / corpus:** no separate `rules validate` subcommand exists; the
  documented `promptpacket rules test rules/repo-rules.json rules/rules-samples.txt --json`
  parses/validates the rules file and exercises samples. Copy `rules/repo-rules.json`
  to `.promptpacket-rules.json` (committed in a temp repo) for
  `promptpacket rules test --corpus rules/corpus-pass.json` (exit 0) and
  `rules/corpus-fail.json` (exit 1). An invalid rules file fails `rules test`
  naming the rule id/reason only.
- **Org policy fixture (offline local repo/file):** copy `rules/org-policy.json`
  unchanged as `rules/org-policy.json` in a temporary git repo, commit it, and
  use the documented pointer form in `.promptpacket.json`:
  ```json
  {
    "orgPolicy": {
      "source": "file:///.../policy-fixture-repo",
      "path": "rules/org-policy.json",
      "commit": "<full 40-hex commit SHA of that temp repo HEAD>",
      "sha256": "sha256:<sha256 of the exact org-policy.json bytes>"
    }
  }
  ```
  (`source` may be a local path or `file://` URI to the temp repo; no network).
  `promptpacket init --no-review-skill --accept-public-repo <basename>` fetches
  and caches it under `<common-git-dir>/promptpacket/org-policy.{json,meta.json}`;
  `promptpacket config --json` then reports `orchestratorPromptCapture`
  forced/locked false with `orgPolicy.inForce: true`, and in-bound repo
  `reasoningTailLength` (e.g. 500 within min 180/max 2000) applies with its
  policy constraint; explicit repo or machine `orchestratorPromptCapture: true`
  or out-of-range `reasoningTailLength` fails loud naming the setting (exit 1,
  value-free). This policy fixture stays in the public fixture tree (it is not
  moved to the private org-rules repo).
- **Review-table display limits:** attach `notes/long-reasoning.json` as a
  `refs/notes/promptpacket` note and drive
  `review-table --table-only [--view list]` with
  `PROMPTPACKET_TABLE_REASONING_TAIL_FLOOR`, `_CEILING`, `_SCALE` and
  `PROMPTPACKET_LIST_REASONING_TAIL_LENGTH` (defaults truncate the start marker
  and keep the end marker; invalid values exit 2 value-free).

Because this README lives inside the mirrored fixture tree, changing it changes
the expected `canary-fixtures/` mirror content: refresh both canary targets'
mirror (and pinned binaries/recorded commit headers as applicable) before the
next live `Canary` workflow run; the tree drift preflight will otherwise
report `STALE CANARY TARGET` for the changed README. The synthetic fixture data
files themselves are unchanged by #102.

## Verification

`canary/fixtures_test.go` (run by `go test ./canary`) checks that every
canonical fixture is present, UTF-8, parseable where JSON, carries its synthetic
markers/required fields, and renders through the built binary as expected:
`<br>` line breaks with literal `<br>` escaped as data, the conditional
`Origin` column with `human`/`orchestrator` cells, the second-commit entry
combined with the present note, long-reasoning tail display truncation, the
rules/corpus fixtures through `promptpacket rules test` (pass exit 0, fail
exit 1), the orchestrator opt-in config through `promptpacket config`, and the
capture seed builder. `TestCanaryCaptureFixturesConsumedByBinary` additionally
runs the built binary's `init`/`capture` against the builder output for OpenCode
(`OPENCODE_DB`), Claude Code (`promptpacket.claudecodeUserDataDir`) and Copilot
CLI (`promptpacket.copilotcliUserDataDir`): captured prompts keep their
synthetic markers, the fake provider-key marker is redacted to
`[REDACTED:api-key]`, reasoning-tail markers are preserved, and the malformed
Claude Code transcript fails loud value-free with zero prompts captured.

## Refresh mirror

When any file here changes, refresh both canary targets' `canary-fixtures/`
mirror (copy this directory's files unchanged, LF-normalized, same relative
paths) **with** the copied `examples/` pipelines, recorded 40-hex upstream
commit headers and pinned binaries, then re-run the manual `Canary` workflow.
The drift preflight rejects a missing or stale `canary-fixtures/` file before
any PR/branch/note mutation.
