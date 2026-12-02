#!/usr/bin/env python3
"""Future-proof MCP wrapper for mcp-server-qdrant (persistent cross-agent memory).

Responsibilities:
1. Auto-detects whether the local native Rust Qdrant daemon (`127.0.0.1:6333`) is
   listening so multiple concurrent agent sessions (`agy`, `opencode`, subagents)
   can share semantic memory without `portalocker` file-lock collisions.
2. Automatically falls back to embedded disk storage (`QDRANT_LOCAL_PATH`) when
   the daemon is not running (e.g., non-systemd environments).
3. Configures lightweight local ONNX FastEmbed (`BAAI/bge-small-en-v1.5`) by default.
"""

from __future__ import annotations

import os
import shutil
import socket
from pathlib import Path

DEFAULT_QDRANT_HOST = "127.0.0.1"
DEFAULT_QDRANT_PORT = 6333
DEFAULT_COLLECTION = "agent_memory"
DEFAULT_EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
DEFAULT_EMBEDDED_DIR = Path.home() / ".local" / "share" / "qdrant-mcp-embedded"


def is_daemon_reachable(host: str = DEFAULT_QDRANT_HOST, port: int = DEFAULT_QDRANT_PORT, timeout: float = 0.15) -> bool:
    """Return True if a local Qdrant HTTP daemon accepts TCP connections."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def build_qdrant_command(
    env: dict[str, str] | None = None,
    *,
    daemon_up: bool | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Construct the uvx command and environment for mcp-server-qdrant."""
    merged_env = dict(os.environ if env is None else env)
    merged_env.setdefault("COLLECTION_NAME", DEFAULT_COLLECTION)
    merged_env.setdefault("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)

    # Respect explicit caller configuration if either QDRANT_URL or QDRANT_LOCAL_PATH is set.
    if not merged_env.get("QDRANT_URL") and not merged_env.get("QDRANT_LOCAL_PATH"):
        reachable = is_daemon_reachable() if daemon_up is None else daemon_up
        if reachable:
            merged_env["QDRANT_URL"] = f"http://{DEFAULT_QDRANT_HOST}:{DEFAULT_QDRANT_PORT}"
        else:
            embedded_path = Path(
                merged_env.get("AGENT_QDRANT_FALLBACK_DIR") or DEFAULT_EMBEDDED_DIR
            ).expanduser()
            embedded_path.mkdir(parents=True, exist_ok=True)
            merged_env["QDRANT_LOCAL_PATH"] = str(embedded_path)

    uvx_bin = shutil.which("uvx", path=merged_env.get("PATH")) or "uvx"
    cmd = [uvx_bin, "mcp-server-qdrant"]
    return cmd, merged_env


def main() -> int:
    cmd, child_env = build_qdrant_command()
    os.execvpe(cmd[0], cmd, child_env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
