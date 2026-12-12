#!/usr/bin/env python3
"""Resolve the preferred worker-model chain from currently available models.

Future-proofing: preference is expressed as families/patterns (current
snapshot: muse-ember free, deepseek free, hy4 free, remaining free models,
local last), so catalog churn — new, renamed, or retired free models — is
absorbed at runtime instead of requiring config edits.

Usage:
  model_chain.py                  # full chain, comma-separated
  model_chain.py --skip <model>   # chain without <model> (for --fallback-model)
  model_chain.py --from-file <f>  # read model list from file instead of opencode
"""

from __future__ import annotations

import argparse
import subprocess
import sys

LOCAL_MODEL = "llama-local/local-coder"

# Ordered family patterns: first entry is an exact ID (current favorite),
# the rest are substring families matched against available model IDs.
PREFERENCE_PATTERNS: list[str] = [
    "opencode/muse-ember-1.1-free",
    "muse-ember",
    "deepseek",
    "hy4",
]


def resolve_chain(available: list[str]) -> list[str]:
    """Order available models by preference; always end with the local model."""
    remaining = list(dict.fromkeys(available))
    chain: list[str] = []

    def take(pred) -> None:
        for model in list(remaining):
            if pred(model):
                chain.append(model)
                remaining.remove(model)

    for pattern in PREFERENCE_PATTERNS:
        if "/" in pattern and remaining.count(pattern):
            take(lambda m, p=pattern: m == p)
        else:
            # Family match within the OpenCode free catalog namespace only
            # (ids there are free-tier models, with or without a -free suffix
            # e.g. opencode/big-pickle). Paid/configured providers (google/)
            # and other local runtimes (ollama/) are never fallback workers.
            take(lambda m, p=pattern: m.startswith("opencode/") and p in m)

    # Remaining free catalog models, in catalog order.
    take(lambda m: m.startswith("opencode/"))
    # Local model is always the last resort (and always present in the chain).
    if LOCAL_MODEL not in chain:
        chain.append(LOCAL_MODEL)
    return chain


def list_available_models() -> list[str]:
    proc = subprocess.run(
        ["opencode", "models"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0:
        proc.stdout and sys.stderr.write(proc.stdout)
        raise SystemExit(f"opencode models failed ({proc.returncode}): {proc.stderr.strip()}")
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Resolve preferred worker model chain")
    parser.add_argument("--skip", default="", help="Model to exclude (e.g. the primary)")
    parser.add_argument("--from-file", default="", help="Read model list from file (one per line)")
    args = parser.parse_args(argv)

    if args.from_file:
        available = [
            line.strip()
            for line in open(args.from_file, encoding="utf-8")
            if line.strip()
        ]
    else:
        available = list_available_models()

    chain = resolve_chain(available)
    if args.skip:
        chain = [m for m in chain if m != args.skip]
    print(",".join(chain))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
