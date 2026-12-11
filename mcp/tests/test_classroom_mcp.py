"""Unit tests for classroom_mcp wrapper."""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import classroom_mcp  # noqa: E402


def test_parse_env_file_handles_comments_quotes_and_blanks(tmp_path: Path):
    env_file = tmp_path / "credentials.env"
    env_file.write_text(
        "\n"
        "# comment line\n"
        "GOOGLE_CLIENT_ID=client-123\n"
        'GOOGLE_CLIENT_SECRET="secret=with=equals"\n'
        "GOOGLE_REFRESH_TOKEN='refresh-456'\n"
        "EMPTY_KEY=\n"
        "INVALID_LINE_WITHOUT_EQUALS\n",
        encoding="utf-8",
    )

    parsed = classroom_mcp.parse_env_file(env_file)
    assert parsed == {
        "GOOGLE_CLIENT_ID": "client-123",
        "GOOGLE_CLIENT_SECRET": "secret=with=equals",
        "GOOGLE_REFRESH_TOKEN": "refresh-456",
    }
    assert classroom_mcp.parse_env_file(tmp_path / "missing.env") == {}


def test_has_credentials_checks_oauth_or_access_token():
    assert classroom_mcp.has_credentials({}) is False
    assert (
        classroom_mcp.has_credentials(
            {"GOOGLE_CLIENT_ID": "id", "GOOGLE_CLIENT_SECRET": "sec"}
        )
        is False
    )
    assert (
        classroom_mcp.has_credentials(
            {
                "GOOGLE_CLIENT_ID": "id",
                "GOOGLE_CLIENT_SECRET": "sec",
                "GOOGLE_REFRESH_TOKEN": "tok",
            }
        )
        is True
    )
    assert classroom_mcp.has_credentials({"GOOGLE_ACCESS_TOKEN": "ya29.xxx"}) is True


def test_build_classroom_command_precedence_and_defaults(tmp_path: Path):
    env_file = tmp_path / "credentials.env"
    env_file.write_text(
        "GOOGLE_CLIENT_ID=from-file\n"
        "GOOGLE_CLIENT_SECRET=secret-from-file\n"
        "GOOGLE_REFRESH_TOKEN=token-from-file\n",
        encoding="utf-8",
    )

    cmd, merged = classroom_mcp.build_classroom_command(
        argv=[],
        env={"GOOGLE_CLIENT_ID": "from-process", "PATH": "/usr/bin"},
        credentials_file=env_file,
    )
    assert cmd[1:] == ["-y", "google-classroom-student-mcp"]
    assert merged["GOOGLE_CLIENT_ID"] == "from-process"
    assert merged["GOOGLE_CLIENT_SECRET"] == "secret-from-file"
    assert merged["GOOGLE_REFRESH_TOKEN"] == "token-from-file"
    assert merged["CLASSROOM_TIMEZONE"] == "America/Sao_Paulo"


def test_build_classroom_command_subcommand_passthrough(tmp_path: Path):
    missing_file = tmp_path / "missing.env"
    for subcmd in ("login", "doctor"):
        cmd, merged = classroom_mcp.build_classroom_command(
            argv=[subcmd],
            env={"CLASSROOM_TIMEZONE": "America/New_York", "PATH": "/usr/bin"},
            credentials_file=missing_file,
        )
        assert cmd[1:] == ["-y", "google-classroom-student-mcp", subcmd]
        assert merged["CLASSROOM_TIMEZONE"] == "America/New_York"


def test_build_classroom_command_adds_npx_dir_to_path(tmp_path: Path, monkeypatch):
    fake_npx = tmp_path / "node-bin" / "npx"
    fake_npx.parent.mkdir()
    fake_npx.write_text("#!/bin/sh\n", encoding="utf-8")
    fake_npx.chmod(0o755)
    monkeypatch.setattr(classroom_mcp, "find_npx", lambda _path=None: str(fake_npx))

    cmd, merged = classroom_mcp.build_classroom_command(
        argv=[],
        env={"PATH": "/usr/bin:/bin"},
        credentials_file=tmp_path / "missing.env",
    )
    assert cmd[0] == str(fake_npx)
    assert merged["PATH"].split(os.pathsep) == [
        str(fake_npx.parent),
        "/usr/bin",
        "/bin",
    ]


def test_fallback_jsonrpc_protocol(tmp_path: Path):
    creds = tmp_path / "credentials.env"
    init_resp = classroom_mcp.handle_fallback_rpc(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05"},
        },
        creds_path=creds,
    )
    assert init_resp is not None
    assert init_resp["result"]["protocolVersion"] == "2024-11-05"
    assert init_resp["result"]["serverInfo"]["name"] == "classroom-mcp-wrapper"

    assert (
        classroom_mcp.handle_fallback_rpc(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}, creds_path=creds
        )
        is None
    )

    ping_resp = classroom_mcp.handle_fallback_rpc(
        {"jsonrpc": "2.0", "id": 2, "method": "ping"}, creds_path=creds
    )
    assert ping_resp == {"jsonrpc": "2.0", "id": 2, "result": {}}

    tools_resp = classroom_mcp.handle_fallback_rpc(
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"}, creds_path=creds
    )
    assert tools_resp["result"]["tools"][0]["name"] == "classroom_setup_status"

    call_resp = classroom_mcp.handle_fallback_rpc(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "classroom_setup_status", "arguments": {}},
        },
        creds_path=creds,
    )
    assert call_resp["result"]["isError"] is False
    assert str(creds) in call_resp["result"]["content"][0]["text"]


def test_init_credentials_file_permissions_and_idempotency(tmp_path: Path):
    creds = tmp_path / "nested" / "credentials.env"
    created = classroom_mcp.init_credentials_file(creds)
    assert created == creds
    assert creds.is_file()
    assert stat.S_IMODE(creds.stat().st_mode) == 0o600
    assert stat.S_IMODE(creds.parent.stat().st_mode) == 0o700
    assert "GOOGLE_CLIENT_ID=" in creds.read_text(encoding="utf-8")

    # Existing file must not be overwritten
    creds.write_text("GOOGLE_CLIENT_ID=keep-me\n", encoding="utf-8")
    classroom_mcp.init_credentials_file(creds)
    assert creds.read_text(encoding="utf-8") == "GOOGLE_CLIENT_ID=keep-me\n"
