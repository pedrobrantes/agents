#!/usr/bin/env python3
"""Periodic watch over the OpenCode model catalog vs. the last known snapshot.

Seeds/updates a state file (~/.local/state/local-llm/model-watch.json), diffs
the watched model set (OpenCode free catalog + llama-local aliases) and the
resolved preference chain against the previous snapshot, and writes a short
Markdown report. Run manually or via the llama-model-watch systemd timer.

Usage:
  model_watch.py                    # check now, print + update report/state
  model_watch.py --quiet-if-unchanged
  model_watch.py --init             # (re)seed baseline without reporting a diff
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

LOCAL_LLM_ROOT = Path(__file__).resolve().parent
if str(LOCAL_LLM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOCAL_LLM_ROOT))

import model_chain  # noqa: E402

STATE_DIR = Path.home() / ".local" / "state" / "local-llm"
DEFAULT_STATE_FILE = STATE_DIR / "model-watch.json"
DEFAULT_REPORT_FILE = STATE_DIR / "model-watch-report.md"

# Watched namespaces: the OpenCode free catalog (volatile) + local aliases.
WATCH_PREFIXES = ("opencode/", "llama-local/")


def watched(models: list[str]) -> list[str]:
    return [m for m in models if m.startswith(WATCH_PREFIXES)]


def diff_snapshots(old: dict | None, new_models: list[str], new_chain: list[str]) -> dict:
    """Compute added/removed watched models and chain change vs. previous state."""
    new_watched = watched(new_models)
    if not old:
        return {
            "first_run": True,
            "added": new_watched,
            "removed": [],
            "chain_changed": True,
            "old_chain": [],
            "new_chain": new_chain,
        }
    old_watched = list(old.get("models") or [])
    return {
        "first_run": False,
        "added": [m for m in new_watched if m not in old_watched],
        "removed": [m for m in old_watched if m not in new_watched],
        "chain_changed": list(old.get("chain") or []) != new_chain,
        "old_chain": list(old.get("chain") or []),
        "new_chain": new_chain,
    }


def has_changes(diff: dict) -> bool:
    return bool(diff["first_run"] or diff["added"] or diff["removed"] or diff["chain_changed"])


def render_report(diff: dict, checked_at: str) -> str:
    lines = [
        f"# Model catalog watch — {checked_at}",
        "",
    ]
    if diff["first_run"]:
        lines += [
            "Baseline initialized (no previous snapshot to compare against).",
            "",
            "## Watched models",
            "",
        ]
        lines += [f"- `{m}`" for m in diff["added"]] + [""]
    else:
        if diff["added"]:
            lines += ["## New models", ""] + [f"- `{m}`" for m in diff["added"]] + [""]
        if diff["removed"]:
            lines += ["## Removed models", ""] + [f"- `{m}`" for m in diff["removed"]] + [""]
        if not diff["added"] and not diff["removed"]:
            lines += ["No catalog changes in the watched set.", ""]
    if diff["chain_changed"]:
        lines += ["## Preference chain changed", "", "Old:"]
        lines += [f"- `{m}`" for m in diff["old_chain"]] or ["- (none)"]
        lines += ["", "New:"]
        lines += [f"- `{m}`" for m in diff["new_chain"]] or ["- (none)"]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def load_state(path: Path) -> dict | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def save_state(path: Path, models: list[str], chain: list[str], checked_at: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "checked_at": checked_at,
        "models": watched(models),
        "chain": chain,
    }
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Watch OpenCode model catalog for changes")
    parser.add_argument("--state-file", type=Path, default=DEFAULT_STATE_FILE)
    parser.add_argument("--report-file", type=Path, default=DEFAULT_REPORT_FILE)
    parser.add_argument("--from-file", default="", help="Read model list from file instead of opencode models")
    parser.add_argument("--quiet-if-unchanged", action="store_true", help="Print nothing when nothing changed")
    parser.add_argument("--init", action="store_true", help="Seed baseline snapshot without reporting a diff")
    args = parser.parse_args(argv)

    state_path = Path(os.environ.get("MODEL_WATCH_STATE") or args.state_file).expanduser()
    report_path = Path(os.environ.get("MODEL_WATCH_REPORT") or args.report_file).expanduser()

    if args.from_file:
        models = [ln.strip() for ln in open(args.from_file, encoding="utf-8") if ln.strip()]
    else:
        models = model_chain.list_available_models()
    chain = model_chain.resolve_chain(models)
    checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    old = None if args.init else load_state(state_path)
    diff = diff_snapshots(old, models, chain)
    report = render_report(diff, checked_at)

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")
    save_state(state_path, models, chain, checked_at)

    if not (args.quiet_if_unchanged and not has_changes(diff)):
        print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
