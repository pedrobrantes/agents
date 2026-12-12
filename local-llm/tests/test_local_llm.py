"""Unit tests for local-llm config, serve, bench, and 24/7 worktree task runner."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

LOCAL_LLM_DIR = Path(__file__).resolve().parents[1]
if str(LOCAL_LLM_DIR) not in sys.path:
    sys.path.insert(0, str(LOCAL_LLM_DIR))

import bench  # noqa: E402
import config  # noqa: E402
import model_chain  # noqa: E402
import model_watch  # noqa: E402
import serve  # noqa: E402
import task_runner  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_local_llm_env(monkeypatch):
    for key in (
        "LLAMA_SERVER_BIN",
        "LLAMA_BENCH_BIN",
        "LLAMA_MODEL_ENV",
        "LLAMA_MODEL_PATH",
        "LLAMA_N_CPU_MOE",
        "LLAMA_HOST",
        "LLAMA_PORT",
        "AGENT_TASKS_DIR",
    ):
        monkeypatch.delenv(key, raising=False)


def test_env_file_roundtrip_and_binary_precedence(tmp_path: Path):
    env_file = tmp_path / "model.env"
    config.write_env_file(
        env_file,
        {"LLAMA_MODEL_PATH": "/models/qwen.gguf", "LLAMA_N_CPU_MOE": "24"},
        header="auto-tuned",
    )
    parsed = config.parse_env_file(env_file)
    assert parsed["LLAMA_MODEL_PATH"] == "/models/qwen.gguf"
    assert parsed["LLAMA_N_CPU_MOE"] == "24"

    local_bin = tmp_path / "bin"
    local_bin.mkdir()
    fake_srv = local_bin / "llama-server"
    fake_srv.write_text("#!/bin/sh\n")
    os.chmod(fake_srv, 0o755)

    assert (
        config.resolve_llama_binary(
            "llama-server",
            {"LLAMA_SERVER_BIN": "/custom/llama-server"},
            local_bin_dir=local_bin,
        )
        == "/custom/llama-server"
    )
    assert config.resolve_llama_binary("llama-server", {}, local_bin_dir=local_bin) == str(fake_srv)


def test_wsl_cuda_env_prepends_lib_dir(tmp_path: Path):
    wsl_lib = tmp_path / "wsl_lib"
    wsl_lib.mkdir()
    out_env = config.with_wsl_cuda_env({"LD_LIBRARY_PATH": "/nix/lib"}, wsl_lib_dir=wsl_lib)
    assert out_env["LD_LIBRARY_PATH"] == f"{wsl_lib}:/nix/lib"

    # Idempotent if already present
    out_env2 = config.with_wsl_cuda_env(out_env, wsl_lib_dir=wsl_lib)
    assert out_env2["LD_LIBRARY_PATH"] == f"{wsl_lib}:/nix/lib"


def test_serve_build_command_flags_and_missing_model(tmp_path: Path, monkeypatch):
    cmd, _env = serve.build_server_command(
        {
            "LLAMA_MODEL_PATH": "/models/qwen3-coder.gguf",
            "LLAMA_N_CPU_MOE": "28",
            "LLAMA_NO_MMAP": "1",
        },
        env={"LLAMA_SERVER_BIN": "/usr/local/bin/llama-server"},
    )
    assert cmd[0] == "/usr/local/bin/llama-server"
    assert "--host" in cmd and cmd[cmd.index("--host") + 1] == "127.0.0.1"
    assert "--jinja" in cmd
    assert "-fa" in cmd and cmd[cmd.index("-fa") + 1] == "on"
    assert "--cache-type-k" in cmd and cmd[cmd.index("--cache-type-k") + 1] == "q8_0"
    assert "--n-cpu-moe" in cmd and cmd[cmd.index("--n-cpu-moe") + 1] == "28"
    assert "--load-mode" in cmd and cmd[cmd.index("--load-mode") + 1] == "none"

    monkeypatch.setenv("LLAMA_MODEL_ENV", str(tmp_path / "missing.env"))
    assert serve.main() == 2


def test_bench_wsl_warning_and_moe_selection():
    warn = bench.check_wsl_memory_warning({"is_wsl": True, "ram_gb": 7.8})
    assert warn is not None and ".wslconfig" in warn
    assert bench.check_wsl_memory_warning({"is_wsl": True, "ram_gb": 12.0}) is None
    assert bench.check_wsl_memory_warning({"is_wsl": False, "ram_gb": 7.8}) is None

    sample_json = json.dumps(
        [
            {"n_prompt": 512, "n_gen": 0, "avg_ts": 215.4},
            {"n_prompt": 0, "n_gen": 128, "avg_ts": 11.75},
        ]
    )
    assert bench.parse_llama_bench_json(sample_json) == (215.4, 11.75)

    best = bench.select_best_candidate(
        [
            {"n_cpu_moe": 0, "ok": False, "prompt_tps": 0.0, "gen_tps": 0.0},
            {"n_cpu_moe": 28, "ok": True, "prompt_tps": 180.0, "gen_tps": 9.2},
            {"n_cpu_moe": 20, "ok": True, "prompt_tps": 210.0, "gen_tps": 12.4},
        ]
    )
    assert best is not None and best["n_cpu_moe"] == 20


def _init_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
    (repo / "hello.txt").write_text("v1\n")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True)
    return repo


def test_task_runner_worktree_isolation_and_verify_gate(tmp_path: Path, monkeypatch):
    tasks_dir = tmp_path / "tasks"
    monkeypatch.setenv("AGENT_TASKS_DIR", str(tasks_dir))
    repo = _init_repo(tmp_path)

    # 1. Successful verified task commits on agent-task/<id> branch without touching main
    task_file = task_runner.add_task(
        repo=repo,
        prompt="update hello.txt",
        verify_cmd="grep -q v2 hello.txt",
        task_id="ok-task",
    )
    assert task_file.parent.name == "inbox"

    def fake_ok_exec(wt: Path, model: str, _prompt: str, _tid: str, _to: int, log: Path):
        (wt / "hello.txt").write_text("v2\n")
        log.write_text(f"ran with {model}\n")
        return 0, "ok"

    res = task_runner.run_task(task_file, executor=fake_ok_exec, health_check=lambda: True)
    assert res["success"] is True
    assert res["committed"] is True
    assert res["branch"] == "agent-task/ok-task"
    assert not (tasks_dir / "worktrees" / "ok-task").exists()
    assert (tasks_dir / "done" / "ok-task.report.md").is_file()
    assert (repo / "hello.txt").read_text() == "v1\n"

    # 2. Failed verify moves task to failed/ and leaves main clean
    bad_file = task_runner.add_task(
        repo=repo,
        prompt="bad edit",
        verify_cmd="false",
        task_id="bad-task",
    )
    res_bad = task_runner.run_task(bad_file, executor=fake_ok_exec, health_check=lambda: True)
    assert res_bad["success"] is False
    assert (tasks_dir / "failed" / "bad-task.json").is_file()
    assert (repo / "hello.txt").read_text() == "v1\n"


def test_task_runner_fallback_and_deferral(tmp_path: Path, monkeypatch):
    tasks_dir = tmp_path / "tasks"
    monkeypatch.setenv("AGENT_TASKS_DIR", str(tasks_dir))
    repo = _init_repo(tmp_path)

    # Deferred in inbox when local server is down and fallback disabled
    t_defer = task_runner.add_task(repo=repo, prompt="stay queued", task_id="defer-task")
    assert task_runner.run_once(health_check=lambda: False) == 0
    assert t_defer.is_file()

    # Uses fallback_model when local server is down and allow_fallback=True
    t_defer.unlink()
    task_runner.add_task(
        repo=repo,
        prompt="use fallback",
        fallback_model="google/gemini-3.8-flash",
        allow_fallback=True,
        task_id="fallback-task",
    )

    seen_models: list[str] = []

    def fake_exec(wt: Path, model: str, _prompt: str, _tid: str, _to: int, log: Path):
        seen_models.append(model)
        (wt / "hello.txt").write_text("fallback\n")
        log.write_text("ok\n")
        return 0, "ok"

    assert task_runner.run_once(executor=fake_exec, health_check=lambda: False) == 0
    assert seen_models == ["google/gemini-3.8-flash"]
    assert (tasks_dir / "done" / "fallback-task.json").is_file()


def test_fallback_chain_tried_in_order_until_success(tmp_path: Path, monkeypatch):
    tasks_dir = tmp_path / "tasks"
    monkeypatch.setenv("AGENT_TASKS_DIR", str(tasks_dir))
    repo = _init_repo(tmp_path)

    chain = (
        "opencode/deepseek-v4.1-flash-free,opencode/hy4-flash-free,"
        "llama-local/local-coder"
    )
    task_file = task_runner.add_task(
        repo=repo,
        prompt="update hello.txt",
        model="opencode/muse-ember-1.1-free",
        fallback_model=chain,
        allow_fallback=True,
        verify_cmd="grep -q chained hello.txt",
        task_id="chain-task",
    )

    # Health-down selection picks the first chain entry for a local primary.
    local_task = {"model": "llama-local/local-coder", "fallback_model": chain, "allow_fallback": True}
    assert task_runner.select_model(local_task, local_healthy=False) == (
        "opencode/deepseek-v4.1-flash-free",
        True,
    )

    seen: list[str] = []

    def flaky_exec(wt: Path, model: str, _prompt: str, _tid: str, _to: int, log: Path):
        seen.append(model)
        log.write_text(f"attempt {model}\n")
        if model != "opencode/hy4-flash-free":
            return 1, "boom"
        (wt / "hello.txt").write_text("chained\n")
        return 0, "ok"

    res = task_runner.run_task(task_file, executor=flaky_exec, health_check=lambda: True)
    assert res["success"] is True
    assert res["fallback_used"] is True
    assert res["model"] == "opencode/hy4-flash-free"
    assert seen == [
        "opencode/muse-ember-1.1-free",
        "opencode/deepseek-v4.1-flash-free",
        "opencode/hy4-flash-free",
    ]


def test_model_chain_resolves_preference_and_survives_catalog_churn():
    # Current catalog: exact favorite first, then deepseek/hy4 families,
    # then remaining free models in catalog order, local always last.
    catalog = [
        "opencode/big-pickle",
        "opencode/deepseek-v4.1-flash-free",
        "opencode/hy4-flash-free",
        "opencode/muse-ember-1.1-free",
        "opencode/mimo-v2.6-flash-free",
        "llama-local/local-coder",
        "google/gemini-3.8-flash",
    ]
    assert model_chain.resolve_chain(catalog) == [
        "opencode/muse-ember-1.1-free",
        "opencode/deepseek-v4.1-flash-free",
        "opencode/hy4-flash-free",
        "opencode/big-pickle",
        "opencode/mimo-v2.6-flash-free",
        "llama-local/local-coder",
    ]
    # Paid/configured providers (google/) are never worker fallbacks.

    # Churn: muse free retired and a new deepseek free appeared — the chain
    # re-resolves by family without any config edit, local still appended.
    churned = [
        "opencode/deepseek-v5-flash-free",
        "opencode/newfree-1-free",
        "opencode/hy4-turbo-free",
    ]
    assert model_chain.resolve_chain(churned) == [
        "opencode/deepseek-v5-flash-free",
        "opencode/hy4-turbo-free",
        "opencode/newfree-1-free",
        "llama-local/local-coder",
    ]


def test_model_watch_diff_against_last_snapshot(tmp_path: Path):
    state = tmp_path / "state.json"
    report = tmp_path / "report.md"
    catalog_v1 = tmp_path / "v1.txt"
    catalog_v1.write_text(
        "opencode/muse-ember-1.1-free\nopencode/deepseek-v4.1-flash-free\n"
        "google/gemini-3.8-flash\nllama-local/local-coder\n",
        encoding="utf-8",
    )
    catalog_v2 = tmp_path / "v2.txt"
    catalog_v2.write_text(
        "opencode/deepseek-v4.1-flash-free\nopencode/hy4-flash-free\n"
        "google/gemini-3.8-flash\nllama-local/local-coder\n",
        encoding="utf-8",
    )

    def run(catalog: Path) -> str:
        assert model_watch.main([
            "--from-file", str(catalog),
            "--state-file", str(state),
            "--report-file", str(report),
        ]) == 0
        return report.read_text(encoding="utf-8")

    first = run(catalog_v1)
    assert "Baseline initialized" in first

    # Unchanged catalog: no news sections, chain unchanged.
    second = run(catalog_v1)
    assert "No catalog changes" in second
    assert "Preference chain changed" not in second

    # Churn: muse retired, hy4 appeared -> diff + chain change reported.
    third = run(catalog_v2)
    assert "opencode/hy4-flash-free" in third
    assert "opencode/muse-ember-1.1-free" in third  # removed section
    assert "Preference chain changed" in third
    saved = json.loads(state.read_text(encoding="utf-8"))
    assert saved["models"] == [
        "opencode/deepseek-v4.1-flash-free",
        "opencode/hy4-flash-free",
        "llama-local/local-coder",
    ]
    assert saved["chain"][0] == "opencode/deepseek-v4.1-flash-free"
    assert saved["chain"][-1] == "llama-local/local-coder"
