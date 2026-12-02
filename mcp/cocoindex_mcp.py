#!/usr/bin/env python3
"""Future-proof MCP wrapper for cocoindex-code (AST semantic code search).

Responsibilities:
1. Detects the enclosing Git repository root from `COCOINDEX_CODE_ROOT_PATH` or `cwd`.
2. Refuses to auto-index `$HOME` directly — if launched in `$HOME` or outside a Git
   repository, serves a lightweight JSON-RPC stdio fallback instead of crashing or
   indexing the entire home directory.
3. Injects `.nix` support (`COCOINDEX_CODE_EXTRA_EXTENSIONS`) and disables telemetry
   by default (`COCOINDEX_DISABLE_USAGE_TRACKING=1`).
4. Launches `cocoindex-code` via `uvx` with local sentence-transformers embeddings
   (overridable via `COCOINDEX_UVX_FROM` for cloud/LiteLLM providers).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

DEFAULT_UVX_FROM = "cocoindex-code[embeddings-local]"
DEFAULT_EXTRA_EXTENSIONS = "nix"


def resolve_project_root(cwd: Path | None = None, env: dict[str, str] | None = None) -> Path | None:
    """Return valid project root Path, or None if in $HOME / outside a Git repo."""
    env_map = env if env is not None else os.environ
    home = Path.home().resolve()

    explicit = env_map.get("COCOINDEX_CODE_ROOT_PATH", "").strip()
    if explicit:
        candidate = Path(explicit).expanduser().resolve()
        if candidate.is_dir() and candidate != home:
            return candidate
        return None

    work_dir = (cwd or Path.cwd()).resolve()
    if work_dir == home:
        return None

    try:
        proc = subprocess.run(
            ["git", "-C", str(work_dir), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            git_root = Path(proc.stdout.strip()).resolve()
            if git_root != home and git_root.is_dir():
                return git_root
    except (OSError, subprocess.TimeoutExpired):
        pass

    return None


def build_uvx_command(project_root: Path, env: dict[str, str] | None = None) -> tuple[list[str], dict[str, str]]:
    """Construct the uvx command list and child environment."""
    merged_env = dict(os.environ if env is None else env)
    merged_env["COCOINDEX_CODE_ROOT_PATH"] = str(project_root)
    merged_env.setdefault("COCOINDEX_DISABLE_USAGE_TRACKING", "1")

    existing_ext = merged_env.get("COCOINDEX_CODE_EXTRA_EXTENSIONS", "").strip()
    if not existing_ext:
        merged_env["COCOINDEX_CODE_EXTRA_EXTENSIONS"] = DEFAULT_EXTRA_EXTENSIONS
    elif "nix" not in {tok.split(":")[0].strip() for tok in existing_ext.split(",")}:
        merged_env["COCOINDEX_CODE_EXTRA_EXTENSIONS"] = f"{existing_ext},{DEFAULT_EXTRA_EXTENSIONS}"

    uvx_bin = shutil.which("uvx", path=merged_env.get("PATH")) or "uvx"
    uvx_from = merged_env.get("COCOINDEX_UVX_FROM", DEFAULT_UVX_FROM).strip() or DEFAULT_UVX_FROM

    cmd = [
        uvx_bin,
        "--prerelease=allow",
        "--from",
        uvx_from,
        "cocoindex-code",
        "serve",
    ]
    return cmd, merged_env


def handle_fallback_rpc(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Handle a single JSON-RPC 2.0 message when running outside a project repo."""
    if "id" not in msg:
        return None

    msg_id = msg["id"]
    method = msg.get("method", "")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    if method == "initialize":
        proto = params.get("protocolVersion") or "2024-11-05"
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "cocoindex-code-wrapper",
                    "version": "1.0.0",
                },
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "tools": [
                    {
                        "name": "search",
                        "description": (
                            "Semantic AST code search (idle outside Git repositories / in $HOME). "
                            "Open the agent inside a project Git repository to enable AST indexing."
                        ),
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "query": {
                                    "type": "string",
                                    "description": "Natural-language or code search query.",
                                }
                            },
                            "required": ["query"],
                        },
                    }
                ]
            },
        }

    if method == "tools/call":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "cocoindex-code is idle because the current workspace is $HOME or not a Git repository. "
                            "Start the agent inside a project repository or use `rg` / `fd` directly."
                        ),
                    }
                ],
                "isError": False,
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def run_fallback_stdio() -> int:
    """Serve non-crashing idle MCP over stdio when outside a project repository."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(msg, dict):
            continue
        resp = handle_fallback_rpc(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


def main() -> int:
    project_root = resolve_project_root()
    if project_root is None:
        return run_fallback_stdio()

    cmd, child_env = build_uvx_command(project_root)
    os.execvpe(cmd[0], cmd, child_env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
