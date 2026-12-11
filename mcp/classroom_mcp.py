#!/usr/bin/env python3
"""Cross-agent MCP wrapper for google-classroom-student-mcp.

Responsibilities:
1. Loads OAuth credentials (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`,
   `GOOGLE_REFRESH_TOKEN`, optional `GOOGLE_ACCESS_TOKEN`) at runtime from
   `~/.config/google-classroom-mcp/credentials.env` so secrets never enter
   `/nix/store` or Git.
2. Defaults `CLASSROOM_TIMEZONE` to `America/Sao_Paulo`.
3. Serves a lightweight JSON-RPC stdio fallback when launched in MCP server
   mode without credentials yet, preventing startup crashes before one-time
   OAuth login.
4. Resolves `npx` across Nix / system PATH and delegates via `os.execvpe`,
   passing through subcommands (`login`, `setup`, `doctor`) plus `init-env`.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

DEFAULT_TIMEZONE = "America/Sao_Paulo"
DEFAULT_CREDENTIALS_FILE = (
    Path.home() / ".config" / "google-classroom-mcp" / "credentials.env"
)
DEFAULT_PACKAGE = "google-classroom-student-mcp"

CREDENTIALS_TEMPLATE = """# Google Classroom MCP (read-only) OAuth credentials
# Fill in GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET from Google Cloud Console
# (Desktop app OAuth client), then run:
#   python3 ~/.agents/mcp/classroom_mcp.py login
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REFRESH_TOKEN=
CLASSROOM_TIMEZONE=America/Sao_Paulo
"""


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE pairs from an env file, skipping comments and blanks."""
    if not path.is_file():
        return {}

    parsed: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        if not value:
            continue
        parsed[key] = value
    return parsed


def find_npx(env_path: str | None = None) -> str:
    """Locate the `npx` executable using PATH and standard Nix locations."""
    found = shutil.which("npx", path=env_path)
    if found:
        return found

    candidates = [
        Path.home() / ".nix-profile" / "bin" / "npx",
        Path("/run/current-system/sw/bin/npx"),
    ]
    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return "npx"


def has_credentials(env: dict[str, str]) -> bool:
    """Return True if Google Classroom OAuth credentials are configured."""
    if env.get("GOOGLE_ACCESS_TOKEN", "").strip():
        return True
    required = ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")
    return all(env.get(k, "").strip() for k in required)


def init_credentials_file(path: Path = DEFAULT_CREDENTIALS_FILE) -> Path:
    """Create the credentials template file (0o600) if missing and print path."""
    target = path.expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(target.parent, 0o700)
    if not target.exists():
        target.write_text(CREDENTIALS_TEMPLATE, encoding="utf-8")
        os.chmod(target, 0o600)
    print(target)
    return target


def resolve_credentials_path(
    env: dict[str, str], credentials_file: Path | None = None
) -> Path:
    """Resolve the active credentials.env path."""
    if credentials_file is not None:
        return credentials_file.expanduser()
    override = env.get("CLASSROOM_CREDENTIALS_FILE", "").strip()
    if override:
        return Path(override).expanduser()
    return DEFAULT_CREDENTIALS_FILE


def build_classroom_command(
    argv: list[str] | None = None,
    env: dict[str, str] | None = None,
    credentials_file: Path | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Build the npx command and merged environment for google-classroom-student-mcp."""
    merged_env = dict(os.environ if env is None else env)
    creds_path = resolve_credentials_path(merged_env, credentials_file)

    for key, value in parse_env_file(creds_path).items():
        merged_env.setdefault(key, value)

    merged_env.setdefault("CLASSROOM_TIMEZONE", DEFAULT_TIMEZONE)

    pkg = merged_env.get("CLASSROOM_MCP_PACKAGE") or DEFAULT_PACKAGE
    extra_args = list(sys.argv[1:] if argv is None else argv)
    npx_bin = find_npx(merged_env.get("PATH"))

    # npx usually starts with `#!/usr/bin/env node`, so ensure the directory
    # containing the resolved npx (and therefore node, in Nix profiles) is on
    # PATH even when the MCP client launches us with a minimal environment.
    npx_dir = str(Path(npx_bin).parent)
    if npx_dir not in ("", "."):
        current_path = merged_env.get("PATH", "")
        merged_env["PATH"] = os.pathsep.join(
            entry for entry in (npx_dir, current_path) if entry
        )

    cmd = [npx_bin, "-y", pkg, *extra_args]
    return cmd, merged_env


def handle_fallback_rpc(
    msg: dict[str, Any], creds_path: Path = DEFAULT_CREDENTIALS_FILE
) -> dict[str, Any] | None:
    """Handle a JSON-RPC 2.0 message when OAuth credentials are not yet configured."""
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
                    "name": "classroom-mcp-wrapper",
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
                        "name": "classroom_setup_status",
                        "description": (
                            "Google Classroom MCP is waiting for one-time OAuth credentials. "
                            f"Fill GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in {creds_path}, "
                            "then run `python3 ~/.agents/mcp/classroom_mcp.py login` and restart the client."
                        ),
                        "inputSchema": {
                            "type": "object",
                            "properties": {},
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
                            "Google Classroom MCP is not authenticated yet.\n"
                            f"1. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to {creds_path}\n"
                            "2. Run: python3 ~/.agents/mcp/classroom_mcp.py login\n"
                            "3. Save GOOGLE_REFRESH_TOKEN in the same file, verify with "
                            "`python3 ~/.agents/mcp/classroom_mcp.py doctor`, and restart the agent."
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


def run_fallback_stdio(creds_path: Path = DEFAULT_CREDENTIALS_FILE) -> int:
    """Serve non-crashing setup-status MCP over stdio until OAuth is configured."""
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
        resp = handle_fallback_rpc(msg, creds_path=creds_path)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entrypoint for MCP execution or `init-env` setup."""
    args = list(sys.argv[1:] if argv is None else argv)
    creds_path = resolve_credentials_path(dict(os.environ))
    if args and args[0] == "init-env":
        init_credentials_file(creds_path)
        return 0

    cmd, child_env = build_classroom_command(args)
    if not args and not has_credentials(child_env):
        return run_fallback_stdio(creds_path)

    os.execvpe(cmd[0], cmd, child_env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
