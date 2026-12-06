"""Unit tests for the agent skills manifest and freshness checker."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import check_skills_freshness as csf  # noqa: E402


def _write_skill(
    skills_dir: Path,
    name: str,
    *,
    fm_name: str | None = None,
    description: str = "Test skill description.",
    body: str = "## Live Documentation Protocol\n\nQuery live docs.\n",
) -> None:
    target_dir = skills_dir / name
    target_dir.mkdir(parents=True, exist_ok=True)
    header_name = fm_name if fm_name is not None else name
    content = (
        f"---\nname: {header_name}\ndescription: {description}\n---\n\n"
        f"# {name}\n\n{body}"
    )
    (target_dir / "SKILL.md").write_text(content, encoding="utf-8")


def _write_manifest(skills_dir: Path, entries: list[dict]) -> Path:
    manifest_path = skills_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps({"schema_version": 1, "skills": entries}, indent=2),
        encoding="utf-8",
    )
    return manifest_path


def _base_entry(name: str = "demo-skill", **overrides: object) -> dict:
    entry = {
        "name": name,
        "category": "agent-infra",
        "source_type": "curated-live",
        "upstream_repo": "example/demo",
        "docs_url": "https://example.com/docs",
        "llms_txt": None,
        "live_docs_source": "context7",
        "context7_library": "example/demo",
        "last_verified": "2026-12-06",
        "last_upstream_ref": "",
        "ttl_days": 60,
    }
    entry.update(overrides)
    return entry


def test_valid_manifest_and_skill_passes_offline(tmp_path: Path):
    skills_dir = tmp_path / "skills"
    _write_skill(
        skills_dir,
        "demo-skill",
        body="```mermaid\nflowchart LR\n    A[\"Client\"] --> B[\"Agent\"]\n```\n",
    )
    manifest = _write_manifest(skills_dir, [_base_entry()])

    rc = csf.main(["--manifest", str(manifest), "--offline", "--today", "2026-12-06"])
    assert rc == 0


def test_detects_missing_skill_mismatch_emoji_and_bad_mermaid(tmp_path: Path):
    skills_dir = tmp_path / "skills"
    _write_skill(
        skills_dir,
        "broken-skill",
        fm_name="wrong-name",
        body=(
            "Has emoji here: \U0001F680\n\n"
            "```mermaid\ngantt\n    section S\n```\n"
            "```mermaid\nflowchart LR\n"
        ),
    )
    manifest = _write_manifest(
        skills_dir,
        [
            _base_entry("broken-skill"),
            _base_entry("missing-skill"),
        ],
    )

    report = csf.run_check(manifest, online=False)
    by_name = {item["name"]: item for item in report["skills"]}

    assert by_name["missing-skill"]["status"] == "error"
    assert any("Missing" in err for err in by_name["missing-skill"]["errors"])

    broken_errors = "\n".join(by_name["broken-skill"]["errors"])
    assert "does not match directory" in broken_errors
    assert "prohibited emoji" in broken_errors
    assert "unsupported mermaid type" in broken_errors
    assert "unclosed mermaid code fence" in broken_errors


def test_detects_ttl_expiry_with_fail_on_stale(tmp_path: Path):
    skills_dir = tmp_path / "skills"
    _write_skill(skills_dir, "demo-skill")
    manifest = _write_manifest(
        skills_dir, [_base_entry(last_verified="2026-01-01", ttl_days=30)]
    )

    rc_warn = csf.main(
        ["--manifest", str(manifest), "--offline", "--today", "2026-03-01"]
    )
    assert rc_warn == 0

    rc_fail = csf.main(
        [
            "--manifest",
            str(manifest),
            "--offline",
            "--today",
            "2026-03-01",
            "--fail-on-stale",
        ]
    )
    assert rc_fail == 1


def test_detects_upstream_drift_and_updates_refs(tmp_path: Path, monkeypatch):
    skills_dir = tmp_path / "skills"
    _write_skill(skills_dir, "demo-skill")
    manifest = _write_manifest(
        skills_dir, [_base_entry(last_upstream_ref="v1.0.0")]
    )

    monkeypatch.setattr(csf, "fetch_upstream_ref", lambda repo, token=None: "v1.2.0")

    report = csf.run_check(manifest, online=True, update_refs=True)
    assert report["summary"]["upstream_drift"] == 1
    assert report["skills"][0]["upstream_drift"] is True

    updated = json.loads(manifest.read_text(encoding="utf-8"))
    assert updated["skills"][0]["last_upstream_ref"] == "v1.2.0"


def test_repo_manifest_passes_offline():
    real_manifest = Path(__file__).resolve().parents[2] / "skills" / "manifest.json"
    report = csf.run_check(real_manifest, online=False)
    assert report["summary"]["total"] == 13
    assert report["summary"]["errors"] == 0
    assert report["summary"]["stale_ttl"] == 0
