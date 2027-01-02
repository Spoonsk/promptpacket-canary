#!/usr/bin/env python3
"""Build runnable synthetic capture fixtures from the canonical seed files.

Python 3 standard library only (json, sqlite3, argparse, datetime, pathlib).
The canonical OpenCode and Copilot CLI capture fixtures are SQLite databases, so
the checked-in fixtures are text seeds with runtime placeholders:

  @REPO_ROOT@  replaced with the temporary repository root path
  @NOW_MS@     replaced with the runtime epoch milliseconds (integer)
  @NOW_ISO@    replaced with the runtime UTC RFC 3339 timestamp

Running this builder materialises the databases and JSONL transcripts under
``--out`` for the #102 CLI feature matrix. Every value is synthetic marker data
("Synthetic"/"fake"/"CANARY-CAPTURE"), never real prompts or credentials.

Usage:
  python3 canary/fixtures/capture/build_capture_fixtures.py \
      --out /tmp/canary-capture --repo-root /tmp/repo [--now 2027-01-02T00:00:00Z]
"""

import argparse
import datetime
import json
import sqlite3
import sys
from pathlib import Path

REPO_PLACEHOLDER = "@REPO_ROOT@"
NOW_MS_PLACEHOLDER = "@NOW_MS@"
NOW_ISO_PLACEHOLDER = "@NOW_ISO@"


class BuildError(Exception):
    pass


def parse_now(raw):
    if not raw:
        return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    if hasattr(datetime.datetime, "fromisoformat"):
        try:
            parsed = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            raise BuildError("--now must be an RFC 3339 UTC timestamp")
        if parsed.tzinfo is None:
            raise BuildError("--now must be an RFC 3339 UTC timestamp")
        return parsed.astimezone(datetime.timezone.utc)
    raise BuildError("this Python lacks datetime.fromisoformat; pass no --now")


def substitute(value, repo_root, now_ms, now_iso):
    if isinstance(value, dict):
        return {k: substitute(v, repo_root, now_ms, now_iso) for k, v in value.items()}
    if isinstance(value, list):
        return [substitute(v, repo_root, now_ms, now_iso) for v in value]
    if isinstance(value, str):
        if value == REPO_PLACEHOLDER:
            return repo_root
        if value == NOW_MS_PLACEHOLDER:
            return now_ms
        if value == NOW_ISO_PLACEHOLDER:
            return now_iso
    return value


def load_seed(path, repo_root, now_ms, now_iso):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception:
        raise BuildError("could not read capture seed: " + path.name)
    return substitute(data, repo_root, now_ms, now_iso)


def encode_claude_project_dir(path):
    out = []
    for ch in path:
        if ch.isascii() and (ch.isalnum() or ch == "-"):
            out.append(ch)
        else:
            out.append("-")
    return "".join(out)


def build_opencode(source_dir, out_dir, data):
    target_dir = out_dir / "opencode"
    target_dir.mkdir(parents=True, exist_ok=True)
    db_path = target_dir / "opencode.db"
    if db_path.exists():
        db_path.unlink()
    db = sqlite3.connect(str(db_path))
    try:
        db.execute(
            "CREATE TABLE session_v2 ("
            "id TEXT PRIMARY KEY, parent_id TEXT, directory TEXT, title TEXT, version TEXT, model TEXT, "
            "time_created INTEGER, time_updated INTEGER)"
        )
        db.execute(
            "CREATE TABLE session_message ("
            "id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, "
            "time_created INTEGER, time_updated INTEGER, data TEXT)"
        )
        db.execute(
            "CREATE TABLE session_part ("
            "message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, "
            "time_created INTEGER, time_updated INTEGER, data TEXT)"
        )
        for session in data.get("sessions") or []:
            db.execute(
                "INSERT INTO session_v2(id,parent_id,directory,title,version,model,time_created,time_updated) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (
                    session["id"],
                    session.get("parentId"),
                    session["directory"],
                    session.get("title", ""),
                    session.get("version", ""),
                    session.get("model", ""),
                    int(session["timeCreated"]),
                    int(session.get("timeUpdated", session["timeCreated"])),
                ),
            )
        for message in data.get("messages") or []:
            db.execute(
                "INSERT INTO session_message(id,session_id,type,seq,time_created,time_updated,data) "
                "VALUES (?,?,?,?,?,?,?)",
                (
                    message["id"],
                    message["sessionId"],
                    message["type"],
                    int(message["seq"]),
                    int(message["timeCreated"]),
                    int(message.get("timeUpdated", message["timeCreated"])),
                    json.dumps(message["data"], ensure_ascii=False, separators=(",", ":")),
                ),
            )
        db.commit()
    finally:
        db.close()
    return [db_path]


def build_copilot_cli(out_dir, data):
    target_dir = out_dir / "copilot-cli"
    target_dir.mkdir(parents=True, exist_ok=True)
    db_path = target_dir / "session-store.db"
    if db_path.exists():
        db_path.unlink()
    db = sqlite3.connect(str(db_path))
    try:
        db.execute(
            "CREATE TABLE sessions ("
            "id TEXT PRIMARY KEY, cwd TEXT, repository TEXT, host_type TEXT, "
            "branch TEXT, summary TEXT, created_at TEXT, updated_at TEXT)"
        )
        db.execute(
            "CREATE TABLE turns ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, turn_index INTEGER, "
            "user_message TEXT, assistant_response TEXT, timestamp TEXT)"
        )
        db.execute(
            "CREATE TABLE session_files ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, file_path TEXT, tool_name TEXT, "
            "turn_index INTEGER, first_seen_at TEXT)"
        )
        db.execute(
            "CREATE TABLE assistant_usage_events ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, turn_index INTEGER, "
            "model TEXT, reasoning_effort TEXT, created_at TEXT, event_id TEXT)"
        )
        session = data["session"]
        db.execute(
            "INSERT INTO sessions(id,cwd,repository,host_type,branch,summary,created_at,updated_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (
                session["id"],
                session.get("cwd", ""),
                session.get("repository", ""),
                session.get("hostType", ""),
                session.get("branch", ""),
                session.get("summary", ""),
                session.get("createdAt", ""),
                session.get("updatedAt", ""),
            ),
        )
        for turn in data.get("turns") or []:
            db.execute(
                "INSERT INTO turns(session_id,turn_index,user_message,assistant_response,timestamp) "
                "VALUES (?,?,?,?,?)",
                (
                    session["id"],
                    int(turn["turnIndex"]),
                    turn["userMessage"],
                    "",
                    turn["timestamp"],
                ),
            )
            if turn.get("model") or turn.get("reasoningEffort"):
                db.execute(
                    "INSERT INTO assistant_usage_events(session_id,turn_index,model,reasoning_effort,created_at,event_id) "
                    "VALUES (?,?,?,?,?,?)",
                    (
                        session["id"],
                        int(turn["turnIndex"]),
                        turn.get("model", ""),
                        turn.get("reasoningEffort", ""),
                        turn["timestamp"],
                        "evt-canary-%d" % int(turn["turnIndex"]),
                    ),
                )
        for file_row in data.get("files") or []:
            db.execute(
                "INSERT INTO session_files(session_id,file_path,tool_name,turn_index,first_seen_at) "
                "VALUES (?,?,?,?,?)",
                (
                    session["id"],
                    file_row["filePath"],
                    file_row.get("toolName", ""),
                    int(file_row["turnIndex"]),
                    session.get("createdAt", ""),
                ),
            )
        db.commit()
    finally:
        db.close()
    written = [db_path]
    events_dir = target_dir / "session-state" / session["id"]
    events_dir.mkdir(parents=True, exist_ok=True)
    events_path = events_dir / "events.jsonl"
    with open(events_path, "w", encoding="utf-8", newline="\n") as handle:
        for event in data.get("events") or []:
            handle.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
    written.append(events_path)
    return written


def render_claude_template(path, repo_root, now_iso):
    text = path.read_text(encoding="utf-8")
    escaped_root = json.dumps(repo_root, ensure_ascii=False)[1:-1]
    return text.replace(REPO_PLACEHOLDER, escaped_root).replace(NOW_ISO_PLACEHOLDER, now_iso)


def build_claudecode(source_dir, out_dir, repo_root, now_iso):
    encoded = encode_claude_project_dir(repo_root)
    written = []
    session_target_dir = out_dir / "claudecode" / "projects" / encoded
    session_target_dir.mkdir(parents=True, exist_ok=True)
    session_target = session_target_dir / "ses_canary_claude_001.jsonl"
    with open(session_target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(render_claude_template(source_dir / "session.jsonl", repo_root, now_iso))
    written.append(session_target)
    malformed_target_dir = out_dir / "claudecode-malformed" / "projects" / encoded
    malformed_target_dir.mkdir(parents=True, exist_ok=True)
    malformed_target = malformed_target_dir / "ses_canary_claude_malformed.jsonl"
    with open(malformed_target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(render_claude_template(source_dir / "malformed.jsonl", repo_root, now_iso))
    written.append(malformed_target)
    malformed_events_dir = out_dir / "copilot-cli-malformed" / "session-state" / "canary-copilot-session"
    malformed_events_dir.mkdir(parents=True, exist_ok=True)
    malformed_events = malformed_events_dir / "events.jsonl"
    with open(malformed_events, "w", encoding="utf-8", newline="\n") as handle:
        handle.write((source_dir.parent / "copilot-cli" / "malformed-events.jsonl").read_text(encoding="utf-8"))
    written.append(malformed_events)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description="Materialise the synthetic canary capture fixtures.")
    parser.add_argument("--out", required=True, help="output directory for the runnable fixtures")
    parser.add_argument("--repo-root", required=True, help="temporary repository root for @REPO_ROOT@")
    parser.add_argument("--now", default="", help="optional RFC 3339 UTC timestamp for @NOW_ISO@/@NOW_MS@")
    args = parser.parse_args(argv)

    source_dir = Path(__file__).resolve().parent
    out_dir = Path(args.out).resolve()
    repo_root = str(Path(args.repo_root).resolve())
    try:
        now = parse_now(args.now)
        now_ms = int(now.timestamp() * 1000)
        now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        out_dir.mkdir(parents=True, exist_ok=True)
        written = []
        opencode_seed = load_seed(source_dir / "opencode" / "seed.json", repo_root, now_ms, now_iso)
        written.extend(build_opencode(source_dir / "opencode", out_dir, opencode_seed))
        copilot_seed = load_seed(source_dir / "copilot-cli" / "seed.json", repo_root, now_ms, now_iso)
        written.extend(build_copilot_cli(out_dir, copilot_seed))
        written.extend(build_claudecode(source_dir / "claudecode", out_dir, repo_root, now_iso))
    except BuildError as exc:
        print("build_capture_fixtures: " + str(exc), file=sys.stderr)
        return 1
    for path in written:
        print("built synthetic capture fixture: " + str(path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
