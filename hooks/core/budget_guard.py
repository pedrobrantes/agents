"""PreInvocation budget guard, anti-loop circuit breaker, and /compact reminder.

Tracks conservative local daily cost estimates in
~/.local/share/agent-hooks/budget-YYYY-MM-DD.json (30-day retention) and blocks
new model invocations via `terminationBehavior: "terminate"` when:
  1. A single turn exceeds `AGENT_HOOKS_MAX_INVOCATIONS_PER_TURN` (default 25).
  2. Estimated daily spend exceeds `AGENT_HOOKS_DAILY_BUDGET_USD` (default $10).

Escape hatch: set `AGENT_HOOKS_BUDGET_OVERRIDE=1` to bypass hard stops.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .policy import AGENT_HOOKS_DATA_DIR, AUDIT_RETENTION_DAYS

DEFAULT_DAILY_BUDGET_USD = 5.0
DEFAULT_WARN_RATIO = 0.80
DEFAULT_MAX_INVOCATIONS_PER_TURN = 25
DEFAULT_COMPACT_WARN_KB = 150
DEFAULT_COMPACT_STEP_KB = 150
DEFAULT_MAX_TRANSCRIPT_KB = 0

SYSTEM_OVERHEAD_TOKENS = 18000
FALLBACK_INPUT_TOKENS = 20000
EST_OUTPUT_TOKENS_PER_INVOCATION = 2500

# Conservative USD per 1M tokens: (input_per_1m, output_per_1m)
_MODEL_PRICING_TIERS: tuple[tuple[re.Pattern[str], tuple[float, float]], ...] = (
    (re.compile(r"\bopus\b", re.IGNORECASE), (5.0, 25.0)),
    (re.compile(r"\b(?:flash[-_ ]?lite|lite|mini|haiku)\b", re.IGNORECASE), (0.15, 0.60)),
    (re.compile(r"\bflash\b", re.IGNORECASE), (0.30, 2.50)),
    (re.compile(r"\b(?:pro|neon|carbon|hydrogen|sonnet|gpt-5|o3)\b", re.IGNORECASE), (2.50, 12.0)),
)
_DEFAULT_PRICING = (2.50, 12.0)


def _data_dir() -> Path:
    override = os.environ.get("AGENT_HOOKS_DATA_DIR")
    return Path(override) if override else AGENT_HOOKS_DATA_DIR


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        return max(0.0, float(raw))
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        return max(1, int(raw))
    except ValueError:
        return default


def pricing_for_model(model_name: str) -> tuple[float, float]:
    name = model_name or ""
    for pattern, prices in _MODEL_PRICING_TIERS:
        if pattern.search(name):
            return prices
    return _DEFAULT_PRICING


def _resolve_transcript_path(transcript_path: str) -> Path | None:
    """Prefer transcript_full.jsonl when available for accurate context size."""
    if not transcript_path:
        return None
    p = Path(transcript_path)
    if p.name == "transcript.jsonl":
        full = p.with_name("transcript_full.jsonl")
        if full.is_file():
            return full
    return p if p.is_file() else None


def estimate_invocation_tokens(transcript_path: str) -> tuple[int, int, int]:
    """Return (est_input_tokens, est_output_tokens, transcript_kb)."""
    target = _resolve_transcript_path(transcript_path)
    if target is not None:
        try:
            size_bytes = target.stat().st_size
            transcript_kb = size_bytes // 1024
            est_in = SYSTEM_OVERHEAD_TOKENS + max(500, size_bytes // 4)
            return est_in, EST_OUTPUT_TOKENS_PER_INVOCATION, transcript_kb
        except OSError:
            pass
    return FALLBACK_INPUT_TOKENS, EST_OUTPUT_TOKENS_PER_INVOCATION, 0


def estimate_cost_usd(model_name: str, input_tokens: int, output_tokens: int) -> float:
    in_rate, out_rate = pricing_for_model(model_name)
    return (input_tokens / 1_000_000.0) * in_rate + (output_tokens / 1_000_000.0) * out_rate


def _budget_file_for_today(base_dir: Path) -> Path:
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return base_dir / f"budget-{day}.json"


def _prune_old_budgets(base_dir: Path, retention_days: int = AUDIT_RETENTION_DAYS) -> None:
    cutoff = datetime.now(timezone.utc).date() - timedelta(days=retention_days)
    for path in base_dir.glob("budget-*.json"):
        date_part = path.stem.removeprefix("budget-")
        try:
            file_date = datetime.strptime(date_part, "%Y-%m-%d").date()
        except ValueError:
            continue
        if file_date < cutoff:
            try:
                path.unlink()
            except OSError:
                pass


def _load_state(path: Path) -> dict[str, Any]:
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "est_cost_usd": 0.0,
        "est_input_tokens": 0,
        "est_output_tokens": 0,
        "invocations": 0,
        "warned_budget": False,
        "compact_warned_kb": {},
        "by_model": {},
    }


def _save_state(path: Path, state: dict[str, Any]) -> None:
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def handle(event: dict[str, Any]) -> dict[str, Any]:
    override = os.environ.get("AGENT_HOOKS_BUDGET_OVERRIDE") == "1"
    enforce_budget = os.environ.get("AGENT_HOOKS_ENFORCE_BUDGET") == "1"
    daily_limit = _env_float("AGENT_HOOKS_DAILY_BUDGET_USD", DEFAULT_DAILY_BUDGET_USD)
    warn_ratio = _env_float("AGENT_HOOKS_WARN_RATIO", DEFAULT_WARN_RATIO)
    max_invocations = _env_int("AGENT_HOOKS_MAX_INVOCATIONS_PER_TURN", DEFAULT_MAX_INVOCATIONS_PER_TURN)
    compact_warn_kb = _env_int("AGENT_HOOKS_COMPACT_WARN_KB", DEFAULT_COMPACT_WARN_KB)
    max_transcript_kb = _env_int("AGENT_HOOKS_MAX_TRANSCRIPT_KB", 0) if os.environ.get("AGENT_HOOKS_MAX_TRANSCRIPT_KB") else DEFAULT_MAX_TRANSCRIPT_KB

    invocation_num = int(event.get("invocation_num") or 0)
    model_name = str(event.get("model_name") or "default")
    conv_id = str(event.get("conversation_id") or "default")
    transcript_path = str(event.get("transcript_path") or "")
    last_user_input = str(event.get("last_user_input") or "").strip()

    # Never block explicit user slash commands (e.g. /compact, /quota).
    is_slash_cmd = last_user_input.startswith("/")

    if not override and not is_slash_cmd and invocation_num > max_invocations:
        return {
            "terminate": True,
            "error_message": (
                f"[budget-guard] Blocked invocation #{invocation_num} (per-turn limit: {max_invocations}). "
                "Possible agent loop detected. Review progress or set AGENT_HOOKS_BUDGET_OVERRIDE=1 to continue."
            ),
        }

    base_dir = _data_dir()
    base_dir.mkdir(parents=True, exist_ok=True)
    budget_path = _budget_file_for_today(base_dir)
    is_new_file = not budget_path.exists()
    state = _load_state(budget_path)

    est_in, est_out, transcript_kb = estimate_invocation_tokens(transcript_path)

    if not override and not is_slash_cmd and max_transcript_kb > 0 and transcript_kb >= max_transcript_kb:
        return {
            "terminate": True,
            "error_message": (
                f"[budget-guard] Session transcript reached ~{transcript_kb} KB (limit: {max_transcript_kb} KB). "
                "Run `/compact` to compress history before continuing, or set AGENT_HOOKS_BUDGET_OVERRIDE=1."
            ),
        }

    step_cost = estimate_cost_usd(model_name, est_in, est_out)
    projected_cost = float(state.get("est_cost_usd") or 0.0) + step_cost

    if enforce_budget and not override and not is_slash_cmd and daily_limit > 0 and projected_cost > daily_limit:
        return {
            "terminate": True,
            "error_message": (
                f"[budget-guard] Daily estimated budget limit reached: "
                f"~${projected_cost:.2f} / ${daily_limit:.2f} USD "
                f"({state.get('invocations', 0)} invocations today). "
                "Set AGENT_HOOKS_BUDGET_OVERRIDE=1 to override for this session."
            ),
        }

    # Record projected invocation usage.
    state["est_cost_usd"] = round(projected_cost, 6)
    state["est_input_tokens"] = int(state.get("est_input_tokens") or 0) + est_in
    state["est_output_tokens"] = int(state.get("est_output_tokens") or 0) + est_out
    state["invocations"] = int(state.get("invocations") or 0) + 1

    by_model = state.setdefault("by_model", {})
    m_entry = by_model.setdefault(model_name, {"invocations": 0, "est_cost_usd": 0.0})
    m_entry["invocations"] = int(m_entry.get("invocations") or 0) + 1
    m_entry["est_cost_usd"] = round(float(m_entry.get("est_cost_usd") or 0.0) + step_cost, 6)

    notices: list[str] = []

    if daily_limit > 0 and not state.get("warned_budget") and projected_cost >= (daily_limit * warn_ratio):
        state["warned_budget"] = True
        pct = int((projected_cost / daily_limit) * 100)
        notices.append(
            f"**[budget-guard]** Daily estimated spend reached ~${projected_cost:.2f} / ${daily_limit:.2f} ({pct}%)."
        )

    compact_map = state.setdefault("compact_warned_kb", {})
    last_warned_kb = int(compact_map.get(conv_id) or 0)
    if transcript_kb >= compact_warn_kb and (
        last_warned_kb == 0 or (transcript_kb - last_warned_kb) >= DEFAULT_COMPACT_STEP_KB
    ):
        compact_map[conv_id] = transcript_kb
        notices.append(
            f"**[budget-guard]** Session transcript is ~{transcript_kb} KB. "
            "Run `/compact` to avoid quadratic token re-send costs."
        )

    _save_state(budget_path, state)
    if is_new_file:
        _prune_old_budgets(base_dir)

    if notices:
        return {"user_markdown": "\n".join(notices)}
    return {}
