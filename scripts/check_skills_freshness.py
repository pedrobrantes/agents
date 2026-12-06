#!/usr/bin/env python3
"""Zero-dependency validator and freshness checker for agent skills."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0000FE0F]")
SUPPORTED_MERMAID_TYPES = (
    "flowchart",
    "graph",
    "sequenceDiagram",
    "stateDiagram",
    "stateDiagram-v2",
    "classDiagram",
    "erDiagram",
    "xychart-beta",
)
HTML_TAG_RE = re.compile(r"<[a-zA-Z/][^>]*>")
ALLOWED_CATEGORIES = {"google-ai", "agent-infra", "engineering-data"}
ALLOWED_SOURCE_TYPES = {"curated-live", "upstream-synced"}
ALLOWED_LIVE_SOURCES = {"google-developer-knowledge", "context7", "llms_txt"}


class UpstreamFetchError(RuntimeError):
    """Raised when querying upstream release or commit metadata fails."""


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    """Extract simple key-value pairs from leading YAML frontmatter."""
    errors: list[str] = []
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, ["Missing opening YAML frontmatter delimiter ('---')"]

    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break

    if end_idx is None:
        return {}, ["Unclosed YAML frontmatter delimiter ('---')"]

    data: dict[str, str] = {}
    current_key: str | None = None
    for line in lines[1:end_idx]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line[0].isspace() and ":" in line:
            key, _, raw_val = line.partition(":")
            key = key.strip()
            val = raw_val.strip().strip('"').strip("'")
            data[key] = val
            current_key = key
        elif current_key is not None and line[0].isspace():
            existing = data.get(current_key, "")
            data[current_key] = f"{existing} {stripped}".strip()

    return data, errors


def check_markdown_files(skill_dir: Path) -> list[str]:
    """Verify zero emojis and valid Mermaid blocks across all markdown files."""
    errors: list[str] = []
    for md_path in sorted(skill_dir.rglob("*.md")):
        rel = md_path.relative_to(skill_dir).as_posix()
        text = md_path.read_text(encoding="utf-8")

        if EMOJI_RE.search(text):
            errors.append(f"{rel}: contains prohibited emoji character")

        in_mermaid = False
        block_lines: list[str] = []
        block_start = 0

        for lineno, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not in_mermaid:
                if stripped.startswith("```mermaid"):
                    in_mermaid = True
                    block_lines = []
                    block_start = lineno
            else:
                if stripped.startswith("```"):
                    in_mermaid = False
                    non_empty = [ln.strip() for ln in block_lines if ln.strip()]
                    if not non_empty:
                        errors.append(f"{rel}:{block_start}: empty mermaid block")
                    else:
                        header = non_empty[0]
                        if not any(header.startswith(t) for t in SUPPORTED_MERMAID_TYPES):
                            errors.append(
                                f"{rel}:{block_start}: unsupported mermaid type '{header}'"
                            )
                        joined = "\n".join(block_lines)
                        if HTML_TAG_RE.search(joined):
                            errors.append(
                                f"{rel}:{block_start}: HTML tag found in mermaid label"
                            )
                else:
                    block_lines.append(line)

        if in_mermaid:
            errors.append(f"{rel}:{block_start}: unclosed mermaid code fence")

    return errors


def _github_get_json(url: str, token: str | None, timeout: int) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "agents-skill-freshness/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_upstream_ref(repo: str, token: str | None = None, timeout: int = 10) -> str:
    """Fetch latest release tag, falling back to latest default-branch commit SHA."""
    release_url = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        data = _github_get_json(release_url, token=token, timeout=timeout)
        tag = str(data.get("tag_name") or "").strip()
        if tag:
            return tag
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise UpstreamFetchError(f"GitHub HTTP {exc.code} for {repo}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise UpstreamFetchError(f"Failed to query {repo}: {exc}") from exc

    commits_url = f"https://api.github.com/repos/{repo}/commits?per_page=1"
    try:
        commits = _github_get_json(commits_url, token=token, timeout=timeout)
        if isinstance(commits, list) and commits:
            sha = str(commits[0].get("sha") or "").strip()
            if sha:
                return sha[:12]
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise UpstreamFetchError(f"Failed to query commits for {repo}: {exc}") from exc

    raise UpstreamFetchError(f"No release tag or commit SHA returned for {repo}")


def validate_skill_entry(
    entry: dict[str, Any],
    skills_dir: Path,
    ref_today: date,
    *,
    online: bool,
    update_refs: bool,
    token: str | None,
) -> dict[str, Any]:
    """Validate one manifest skill entry offline and optionally against upstream."""
    name = str(entry.get("name") or "").strip()
    errors: list[str] = []
    warnings: list[str] = []

    if not name:
        return {
            "name": "<missing>",
            "status": "error",
            "errors": ["Entry missing non-empty 'name'"],
            "warnings": [],
            "stale_ttl": False,
            "upstream_drift": False,
            "age_days": None,
            "upstream_ref": None,
        }

    if entry.get("category") not in ALLOWED_CATEGORIES:
        errors.append(f"Invalid category '{entry.get('category')}'")
    if entry.get("source_type") not in ALLOWED_SOURCE_TYPES:
        errors.append(f"Invalid source_type '{entry.get('source_type')}'")
    if entry.get("live_docs_source") not in ALLOWED_LIVE_SOURCES:
        errors.append(f"Invalid live_docs_source '{entry.get('live_docs_source')}'")

    skill_dir = skills_dir / name
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        errors.append(f"Missing {skill_md}")
    else:
        fm, fm_errors = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        errors.extend(fm_errors)
        fm_name = fm.get("name", "")
        if fm_name != name:
            errors.append(
                f"SKILL.md frontmatter name '{fm_name}' does not match directory '{name}'"
            )
        if not fm.get("description", "").strip():
            errors.append("SKILL.md frontmatter missing non-empty 'description'")

        errors.extend(check_markdown_files(skill_dir))

    stale_ttl = False
    age_days: int | None = None
    try:
        verified = date.fromisoformat(str(entry.get("last_verified") or ""))
        ttl_days = int(entry.get("ttl_days"))
        if ttl_days <= 0:
            errors.append("ttl_days must be positive")
        else:
            age_days = (ref_today - verified).days
            if age_days > ttl_days:
                stale_ttl = True
                warnings.append(
                    f"TTL expired ({age_days}d > {ttl_days}d; verified {verified.isoformat()})"
                )
    except (ValueError, TypeError):
        errors.append("Invalid 'last_verified' ISO date or integer 'ttl_days'")

    upstream_drift = False
    fetched_ref: str | None = None
    repo = str(entry.get("upstream_repo") or "").strip()
    if online and repo:
        try:
            fetched_ref = fetch_upstream_ref(repo, token=token)
            recorded_ref = str(entry.get("last_upstream_ref") or "").strip()
            if recorded_ref and fetched_ref != recorded_ref:
                upstream_drift = True
                warnings.append(
                    f"Upstream drift: recorded '{recorded_ref}', latest '{fetched_ref}'"
                )
            if update_refs:
                entry["last_upstream_ref"] = fetched_ref
        except UpstreamFetchError as exc:
            warnings.append(f"Upstream check skipped: {exc}")

    status = "error" if errors else ("stale" if (stale_ttl or upstream_drift) else "ok")
    return {
        "name": name,
        "status": status,
        "errors": errors,
        "warnings": warnings,
        "stale_ttl": stale_ttl,
        "upstream_drift": upstream_drift,
        "age_days": age_days,
        "upstream_ref": fetched_ref,
    }


def run_check(
    manifest_path: Path,
    *,
    online: bool = False,
    update_refs: bool = False,
    today: date | None = None,
    token: str | None = None,
) -> dict[str, Any]:
    """Validate all entries in a skills manifest and return structured results."""
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    if raw.get("schema_version") != 1 or not isinstance(raw.get("skills"), list):
        raise ValueError("Manifest must define schema_version == 1 and a 'skills' list")

    skills_dir = manifest_path.parent
    ref_today = today or date.today()
    auth_token = token if token is not None else os.environ.get("GITHUB_TOKEN")

    results: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    for entry in raw["skills"]:
        if not isinstance(entry, dict):
            continue
        result = validate_skill_entry(
            entry,
            skills_dir,
            ref_today,
            online=online,
            update_refs=update_refs,
            token=auth_token,
        )
        name = result["name"]
        if name in seen_names:
            result["errors"].append(f"Duplicate manifest entry '{name}'")
            result["status"] = "error"
        seen_names.add(name)
        results.append(result)

    if online and update_refs:
        manifest_path.write_text(
            json.dumps(raw, indent=2) + "\n", encoding="utf-8"
        )

    summary = {
        "total": len(results),
        "ok": sum(1 for r in results if r["status"] == "ok"),
        "errors": sum(len(r["errors"]) for r in results),
        "stale_ttl": sum(1 for r in results if r["stale_ttl"]),
        "upstream_drift": sum(1 for r in results if r["upstream_drift"]),
        "warnings": sum(len(r["warnings"]) for r in results),
    }
    return {
        "manifest": str(manifest_path),
        "today": ref_today.isoformat(),
        "mode": "online" if online else "offline",
        "summary": summary,
        "skills": results,
    }


def _format_human_report(report: dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        (
            f"Skills check ({report['mode']}, {report['today']}): "
            f"{s['total']} skill(s), {s['ok']} ok, "
            f"{s['errors']} error(s), {s['stale_ttl']} stale TTL, "
            f"{s['upstream_drift']} upstream drift."
        )
    ]
    for item in report["skills"]:
        for err in item["errors"]:
            lines.append(f"  [ERROR] {item['name']}: {err}")
        for warn in item["warnings"]:
            lines.append(f"  [WARN]  {item['name']}: {warn}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    default_manifest = Path(__file__).resolve().parents[1] / "skills" / "manifest.json"
    parser = argparse.ArgumentParser(description="Validate and check skill freshness.")
    parser.add_argument(
        "--manifest",
        type=Path,
        default=default_manifest,
        help="Path to skills/manifest.json",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--offline",
        action="store_true",
        help="Run structural and TTL checks only (default).",
    )
    mode_group.add_argument(
        "--online",
        action="store_true",
        help="Also query GitHub API for latest release/commit refs.",
    )
    parser.add_argument("--json", action="store_true", help="Output JSON report.")
    parser.add_argument(
        "--fail-on-stale",
        action="store_true",
        help="Exit non-zero if any skill has expired TTL or upstream drift.",
    )
    parser.add_argument(
        "--update-refs",
        action="store_true",
        help="Persist fetched upstream refs into manifest.json (requires --online).",
    )
    parser.add_argument(
        "--today",
        type=str,
        default=None,
        help="Override current date (YYYY-MM-DD) for deterministic TTL checks.",
    )

    args = parser.parse_args(argv)
    if args.update_refs and not args.online:
        parser.error("--update-refs requires --online")

    if not args.manifest.is_file():
        print(f"Manifest not found: {args.manifest}", file=sys.stderr)
        return 2

    ref_today = date.fromisoformat(args.today) if args.today else None
    report = run_check(
        args.manifest,
        online=args.online,
        update_refs=args.update_refs,
        today=ref_today,
    )

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(_format_human_report(report))

    s = report["summary"]
    if s["errors"] > 0:
        return 1
    if args.fail_on_stale and (s["stale_ttl"] > 0 or s["upstream_drift"] > 0):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
