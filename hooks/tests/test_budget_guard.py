"""Unit tests for PreInvocation budget guard, anti-loop, and /compact reminders."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

import dispatch  # noqa: E402
from core import budget_guard  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_budget_env(monkeypatch):
    for var in (
        "AGENT_HOOKS_BUDGET_OVERRIDE",
        "AGENT_HOOKS_ENFORCE_BUDGET",
        "AGENT_HOOKS_DAILY_BUDGET_USD",
        "AGENT_HOOKS_WARN_RATIO",
        "AGENT_HOOKS_MAX_INVOCATIONS_PER_TURN",
        "AGENT_HOOKS_COMPACT_WARN_KB",
        "AGENT_HOOKS_MAX_TRANSCRIPT_KB",
    ):
        monkeypatch.delenv(var, raising=False)


def test_blocks_per_turn_loop_limit(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AGENT_HOOKS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AGENT_HOOKS_MAX_INVOCATIONS_PER_TURN", "5")

    out, code = dispatch.dispatch_payload(
        "agy",
        "budget-guard",
        {
            "hookEventName": "PreInvocation",
            "conversationId": "c1",
            "modelName": "Gemini 4 Neon (Medium)",
            "invocationNum": 6,
            "cwd": "/tmp",
        },
    )
    assert code == 0
    assert out["terminationBehavior"] == "terminate"
    assert "per-turn limit: 5" in out["injectSteps"][0]["errorMessage"]["userMessage"]


def test_warns_at_80_percent_and_blocks_when_enforced(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AGENT_HOOKS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AGENT_HOOKS_DAILY_BUDGET_USD", "0.15")
    monkeypatch.setenv("AGENT_HOOKS_WARN_RATIO", "0.80")
    monkeypatch.setenv("AGENT_HOOKS_ENFORCE_BUDGET", "1")

    transcript = tmp_path / "transcript.jsonl"
    transcript.write_text("x" * 20_000)
    # Also create larger transcript_full.jsonl to verify full transcript preference.
    full_transcript = tmp_path / "transcript_full.jsonl"
    # ~100 KB -> 25k + 18k overhead = 43k in (~$0.1075) + 2.5k out ($0.03) ~= $0.1375 (91% of $0.15)
    full_transcript.write_text("x" * 100_000)

    payload = {
        "hookEventName": "PreInvocation",
        "conversationId": "c2",
        "modelName": "Gemini 4 Neon (Medium)",
        "invocationNum": 1,
        "transcriptPath": str(transcript),
        "cwd": "/tmp",
    }

    first_out, _ = dispatch.dispatch_payload("agy", "budget-guard", payload)
    assert first_out.get("terminationBehavior", "") == ""
    md = first_out["injectSteps"][0]["systemMessage"]["metadata"]["user_markdown"]
    assert "80%" in md or "86%" in md or "budget-guard" in md

    # Second call exceeds $0.05 limit -> hard terminate
    second_out, _ = dispatch.dispatch_payload("agy", "budget-guard", payload)
    assert second_out["terminationBehavior"] == "terminate"
    assert "Daily estimated budget limit reached" in second_out["injectSteps"][0]["errorMessage"]["userMessage"]

    # Override env var bypasses termination
    monkeypatch.setenv("AGENT_HOOKS_BUDGET_OVERRIDE", "1")
    override_out, _ = dispatch.dispatch_payload("agy", "budget-guard", payload)
    assert override_out.get("terminationBehavior", "") == ""


def test_suggests_compact_on_large_transcript_without_spam(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AGENT_HOOKS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AGENT_HOOKS_DAILY_BUDGET_USD", "10.0")
    monkeypatch.setenv("AGENT_HOOKS_COMPACT_WARN_KB", "50")

    transcript = tmp_path / "big.jsonl"
    transcript.write_text("a" * (60 * 1024))

    payload = {
        "hookEventName": "PreInvocation",
        "conversationId": "c3",
        "modelName": "gemini-flash",
        "invocationNum": 1,
        "transcriptPath": str(transcript),
        "cwd": "/tmp",
    }

    out1, _ = dispatch.dispatch_payload("agy", "budget-guard", payload)
    md1 = out1["injectSteps"][0]["systemMessage"]["metadata"]["user_markdown"]
    assert "/compact" in md1

    # Immediate next call at same size must NOT repeat the warning
    out2, _ = dispatch.dispatch_payload("agy", "budget-guard", payload)
    assert out2 == {}


def test_pricing_tiers():
    assert budget_guard.pricing_for_model("gemini-2.5-flash")[0] < budget_guard.pricing_for_model("gemini-pro")[0]
    assert budget_guard.pricing_for_model("claude-opus")[1] > budget_guard.pricing_for_model("claude-sonnet")[1]
    assert budget_guard.pricing_for_model("gemini-4-carbon-medium") == (2.50, 12.0)
    assert budget_guard.pricing_for_model("gemini-4-hydrogen-medium") == (2.50, 12.0)


def test_blocks_oversized_transcript_requiring_compact(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("AGENT_HOOKS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AGENT_HOOKS_DAILY_BUDGET_USD", "50.0")
    monkeypatch.setenv("AGENT_HOOKS_MAX_TRANSCRIPT_KB", "100")

    transcript = tmp_path / "transcript.jsonl"
    transcript.write_text("a" * (110 * 1024))

    out, code = dispatch.dispatch_payload(
        "agy",
        "budget-guard",
        {
            "hookEventName": "PreInvocation",
            "conversationId": "c4",
            "modelName": "gemini-4-neon-medium",
            "invocationNum": 1,
            "transcriptPath": str(transcript),
            "cwd": "/tmp",
        },
    )
    assert code == 0
    assert out["terminationBehavior"] == "terminate"
    assert "/compact" in out["injectSteps"][0]["errorMessage"]["userMessage"]

    # Slash commands like /compact must never be blocked
    out_slash, _ = dispatch.dispatch_payload(
        "agy",
        "budget-guard",
        {
            "hookEventName": "PreInvocation",
            "conversationId": "c4",
            "modelName": "gemini-4-neon-medium",
            "invocationNum": 1,
            "transcriptPath": str(transcript),
            "lastUserInput": "/compact",
            "cwd": "/tmp",
        },
    )
    assert out_slash.get("terminationBehavior", "") == ""
