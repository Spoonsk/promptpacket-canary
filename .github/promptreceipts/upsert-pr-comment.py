#!/usr/bin/env python3
"""Create or update the single promptreceipts PR comment on GitHub.

Copy-and-own example, Python 3 standard library only. Credentials come from
the workflow's built-in GITHUB_TOKEN (or GH_TOKEN); no server or webhook auth.

Inputs:
  --extract-json PATH   output of `promptreceipts extract <range>`
  --body-file PATH      output of `promptreceipts review-table <range>`
Environment:
  GITHUB_REPOSITORY     owner/repo (set by GitHub Actions)
  PR_NUMBER             pull request number
  GITHUB_TOKEN/GH_TOKEN token with pull-requests: write
  GITHUB_API_URL        API base URL (default https://api.github.com)
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

MARKER = "<!-- promptreceipts-pr-comment -->"

MISSING_NOTICE = (
    "**No prompt log attached** — no `refs/notes/promptreceipts` note exists for "
    "any commit in this PR range. This is an advisory finding, not a merge "
    "blocker: check that `promptreceipts init` and capture are working in the "
    "author's clone and that the notes ref was pushed."
)

EMPTY_NOTICE = (
    "**No prompt entries attached** — a `refs/notes/promptreceipts` note exists "
    "in this PR range but contains zero entries (empty prompt log). This is an "
    "advisory finding, not a merge blocker."
)

FOOTER = (
    "This comment is updated in place on new commits by the example "
    "promptreceipts pipeline (advisory only; never blocks a PR and never "
    "replaces code review)."
)


def build_comment(extract_state, table_markdown):
    """Compose the marked comment body: notice for missing/empty logs, then table."""
    parts = [MARKER, ""]
    if extract_state == "missing":
        parts.extend([MISSING_NOTICE, ""])
    elif extract_state == "empty":
        parts.extend([EMPTY_NOTICE, ""])
    parts.append(table_markdown.rstrip("\n"))
    parts.extend(["", FOOTER, ""])
    return "\n".join(parts)


def read_extract_state(path):
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    state = data.get("state")
    if state not in ("present", "empty", "missing"):
        raise ValueError("extract JSON has an unexpected state: %r" % (state,))
    return state


class GitHubAPI:
    def __init__(self, api_url, repository, token):
        parts = repository.split("/")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise ValueError("GITHUB_REPOSITORY must be owner/repo")
        owner, repo = parts
        base = api_url.rstrip("/")
        self.repo_path = "%s/repos/%s/%s" % (
            base,
            urllib.parse.quote(owner, safe=""),
            urllib.parse.quote(repo, safe=""),
        )
        self.token = token

    def request(self, method, url, payload=None):
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer %s" % self.token,
            "User-Agent": "promptreceipts-example-pipeline",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(
                "GitHub API %s %s failed: HTTP %s: %s"
                % (method, url, err.code, body)
            ) from None

    def list_comments(self, pr_number):
        comments = []
        page = 1
        while True:
            url = "%s/issues/%s/comments?per_page=100&page=%d" % (
                self.repo_path,
                urllib.parse.quote(str(pr_number), safe=""),
                page,
            )
            batch = self.request("GET", url)
            if not isinstance(batch, list):
                raise RuntimeError("GitHub API returned a non-list when listing PR comments")
            comments.extend(batch)
            if len(batch) < 100:
                return comments
            page += 1

    def upsert(self, pr_number, body):
        matches = [
            comment
            for comment in self.list_comments(pr_number)
            if MARKER in (comment.get("body") or "")
        ]
        if len(matches) > 1:
            print(
                "Found %d comments with the promptreceipts marker; updating the first and leaving the others untouched."
                % len(matches)
            )
        if matches:
            comment_id = matches[0].get("id")
            self.request(
                "PATCH",
                "%s/issues/comments/%s" % (
                    self.repo_path,
                    urllib.parse.quote(str(comment_id), safe=""),
                ),
                {"body": body},
            )
            return "updated", comment_id
        created = self.request(
            "POST",
            "%s/issues/%s/comments" % (
                self.repo_path,
                urllib.parse.quote(str(pr_number), safe=""),
            ),
            {"body": body},
        )
        return "created", created.get("id")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Create or update the single marker-identified promptreceipts PR comment."
    )
    parser.add_argument("--extract-json", required=True, help="promptreceipts extract output file")
    parser.add_argument("--body-file", required=True, help="promptreceipts review-table markdown file")
    args = parser.parse_args(argv)

    repository = os.environ.get("GITHUB_REPOSITORY", "").strip()
    pr_number = os.environ.get("PR_NUMBER", "").strip()
    token = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    api_url = os.environ.get("GITHUB_API_URL", "").strip() or "https://api.github.com"
    if not repository or not pr_number or not token:
        parser.error("GITHUB_REPOSITORY, PR_NUMBER and GITHUB_TOKEN (or GH_TOKEN) are required")
    if not pr_number.isdigit():
        parser.error("PR_NUMBER must be a numeric pull request number")

    state = read_extract_state(args.extract_json)
    with open(args.body_file, "r", encoding="utf-8") as handle:
        table = handle.read()
    body = build_comment(state, table)

    action, comment_id = GitHubAPI(api_url, repository, token).upsert(pr_number, body)
    print("promptreceipts PR comment %s (comment id: %s)" % (action, comment_id))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("upsert-pr-comment: %s" % exc, file=sys.stderr)
        sys.exit(1)
