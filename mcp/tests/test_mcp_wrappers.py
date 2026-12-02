"""Unit tests for cocoindex-code and qdrant-memory MCP wrappers."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cocoindex_mcp  # noqa: E402
import qdrant_mcp  # noqa: E402


def test_cocoindex_refuses_home_and_non_git_dirs(tmp_path: Path):
    assert cocoindex_mcp.resolve_project_root(cwd=Path.home(), env={}) is None
    assert cocoindex_mcp.resolve_project_root(cwd=tmp_path, env={}) is None
    assert (
        cocoindex_mcp.resolve_project_root(
            cwd=tmp_path, env={"COCOINDEX_CODE_ROOT_PATH": str(Path.home())}
        )
        is None
    )


def test_cocoindex_detects_git_repo_and_injects_nix_extension(tmp_path: Path):
    repo = tmp_path / "proj"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    sub = repo / "src"
    sub.mkdir()

    resolved = cocoindex_mcp.resolve_project_root(cwd=sub, env={})
    assert resolved == repo.resolve()

    cmd, env = cocoindex_mcp.build_uvx_command(repo, env={"PATH": "/usr/bin"})
    assert "cocoindex-code" in cmd
    assert "serve" in cmd
    assert env["COCOINDEX_CODE_ROOT_PATH"] == str(repo)
    assert "nix" in env["COCOINDEX_CODE_EXTRA_EXTENSIONS"]
    assert env["COCOINDEX_DISABLE_USAGE_TRACKING"] == "1"


def test_cocoindex_fallback_jsonrpc_protocol():
    init_resp = cocoindex_mcp.handle_fallback_rpc(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}
    )
    assert init_resp is not None
    assert init_resp["result"]["protocolVersion"] == "2024-11-05"

    # Notifications without id must return None
    assert cocoindex_mcp.handle_fallback_rpc({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None

    tools_resp = cocoindex_mcp.handle_fallback_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert tools_resp["result"]["tools"][0]["name"] == "search"

    call_resp = cocoindex_mcp.handle_fallback_rpc(
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "search", "arguments": {"query": "auth"}}}
    )
    assert call_resp["result"]["isError"] is False
    assert "idle" in call_resp["result"]["content"][0]["text"]


def test_qdrant_wrapper_prefers_daemon_and_falls_back_to_embedded(tmp_path: Path):
    cmd_daemon, env_daemon = qdrant_mcp.build_qdrant_command(env={}, daemon_up=True)
    assert cmd_daemon[-1] == "mcp-server-qdrant"
    assert env_daemon["QDRANT_URL"] == "http://127.0.0.1:6333"
    assert "QDRANT_LOCAL_PATH" not in env_daemon
    assert env_daemon["COLLECTION_NAME"] == "agent_memory"

    fallback_dir = tmp_path / "qdrant-fallback"
    _, env_embedded = qdrant_mcp.build_qdrant_command(
        env={"AGENT_QDRANT_FALLBACK_DIR": str(fallback_dir)},
        daemon_up=False,
    )
    assert "QDRANT_URL" not in env_embedded
    assert env_embedded["QDRANT_LOCAL_PATH"] == str(fallback_dir)
    assert fallback_dir.is_dir()
