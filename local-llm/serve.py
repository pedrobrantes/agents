#!/usr/bin/env python3
"""Systemd entrypoint for llama-server tuned for 8GB VRAM + 16GB RAM setups."""

from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path

LOCAL_LLM_ROOT = Path(__file__).resolve().parent
if str(LOCAL_LLM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOCAL_LLM_ROOT))

from config import MODEL_ENV_FILE, parse_env_file, resolve_llama_binary, with_wsl_cuda_env  # noqa: E402


def build_server_command(
    cfg: dict[str, str],
    env: dict[str, str] | None = None,
) -> tuple[list[str], dict[str, str]]:
    """Construct the llama-server argv and environment from model.env settings."""
    child_env = with_wsl_cuda_env(env)
    merged_cfg = {**cfg}
    for key in (
        "LLAMA_SERVER_BIN",
        "LLAMA_MODEL_PATH",
        "LLAMA_ALIAS",
        "LLAMA_HOST",
        "LLAMA_PORT",
        "LLAMA_NGL",
        "LLAMA_CTX_SIZE",
        "LLAMA_PARALLEL",
        "LLAMA_CACHE_TYPE_K",
        "LLAMA_CACHE_TYPE_V",
        "LLAMA_CACHE_REUSE",
        "LLAMA_THREADS",
        "LLAMA_N_CPU_MOE",
        "LLAMA_NO_MMAP",
        "LLAMA_EXTRA_ARGS",
    ):
        if key in child_env and child_env[key].strip():
            merged_cfg[key] = child_env[key].strip()

    binary = resolve_llama_binary("llama-server", {**child_env, **merged_cfg})
    model_path = merged_cfg.get("LLAMA_MODEL_PATH", "").strip()
    host = merged_cfg.get("LLAMA_HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = merged_cfg.get("LLAMA_PORT", "8080").strip() or "8080"
    alias = merged_cfg.get("LLAMA_ALIAS", "local-coder").strip() or "local-coder"
    ngl = merged_cfg.get("LLAMA_NGL", "99").strip() or "99"
    ctx_size = merged_cfg.get("LLAMA_CTX_SIZE", "16384").strip() or "16384"
    parallel = merged_cfg.get("LLAMA_PARALLEL", "1").strip() or "1"
    cache_k = merged_cfg.get("LLAMA_CACHE_TYPE_K", "q8_0").strip() or "q8_0"
    cache_v = merged_cfg.get("LLAMA_CACHE_TYPE_V", "q8_0").strip() or "q8_0"
    cache_reuse = merged_cfg.get("LLAMA_CACHE_REUSE", "256").strip() or "256"
    threads = merged_cfg.get("LLAMA_THREADS", "6").strip() or "6"

    cmd = [
        binary,
        "-m",
        model_path,
        "--alias",
        alias,
        "--host",
        host,
        "--port",
        port,
        "-ngl",
        ngl,
        "-c",
        ctx_size,
        "--parallel",
        parallel,
        "-fa",
        "on",
        "--cache-type-k",
        cache_k,
        "--cache-type-v",
        cache_v,
        "--cache-reuse",
        cache_reuse,
        "--jinja",
        "--metrics",
        "-t",
        threads,
    ]

    n_cpu_moe = merged_cfg.get("LLAMA_N_CPU_MOE", "").strip()
    if n_cpu_moe:
        try:
            if int(n_cpu_moe) > 0:
                cmd.extend(["--n-cpu-moe", str(int(n_cpu_moe))])
        except ValueError:
            pass

    if merged_cfg.get("LLAMA_NO_MMAP", "").strip() in ("1", "true", "yes"):
        # llama.cpp >= b13171 dropped --no-mmap; --load-mode none reads tensors into RAM.
        cmd.extend(["--load-mode", "none"])

    extra_args = merged_cfg.get("LLAMA_EXTRA_ARGS", "").strip()
    if extra_args:
        cmd.extend(shlex.split(extra_args))

    return cmd, child_env


def main() -> int:
    env_file = Path(os.environ.get("LLAMA_MODEL_ENV") or MODEL_ENV_FILE).expanduser()
    cfg = parse_env_file(env_file)
    model_path_str = (os.environ.get("LLAMA_MODEL_PATH") or cfg.get("LLAMA_MODEL_PATH", "")).strip()

    if not model_path_str:
        sys.stderr.write(
            f"[llama-server] LLAMA_MODEL_PATH is not configured in {env_file}.\n"
            "Run `llm-bench --model /path/to/model.gguf --write-env` or copy "
            "~/.config/llama-server/model.env.example to ~/.config/llama-server/model.env.\n"
        )
        return 2

    model_path = Path(model_path_str).expanduser()
    if not model_path.is_file():
        sys.stderr.write(
            f"[llama-server] Model file not found: {model_path}\n"
            f"Update LLAMA_MODEL_PATH in {env_file} or re-run `llm-bench --model <path> --write-env`.\n"
        )
        return 2

    cfg["LLAMA_MODEL_PATH"] = str(model_path)
    cmd, child_env = build_server_command(cfg)
    os.execvpe(cmd[0], cmd, child_env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
