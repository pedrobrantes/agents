#!/usr/bin/env python3
"""Hardware readiness check and llama-bench --n-cpu-moe auto-tuner."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

LOCAL_LLM_ROOT = Path(__file__).resolve().parent
if str(LOCAL_LLM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOCAL_LLM_ROOT))

from config import MODEL_ENV_FILE, resolve_llama_binary, with_wsl_cuda_env, write_env_file  # noqa: E402


def _read_meminfo_gb(meminfo_path: Path = Path("/proc/meminfo")) -> float:
    try:
        for line in meminfo_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("MemTotal:"):
                kb = int(line.split()[1])
                return round(kb / (1024 * 1024), 2)
    except (OSError, ValueError, IndexError):
        pass
    return 0.0


def _is_wsl(proc_version: Path = Path("/proc/version")) -> bool:
    try:
        text = proc_version.read_text(encoding="utf-8", errors="replace").lower()
        return "microsoft" in text or "wsl" in text
    except OSError:
        return False


def detect_system_info() -> dict[str, Any]:
    """Collect host RAM, WSL2 status, and NVIDIA GPU VRAM (if present)."""
    info: dict[str, Any] = {
        "ram_gb": _read_meminfo_gb(),
        "is_wsl": _is_wsl(),
        "gpu_name": None,
        "vram_mb": 0,
        "llama_server_bin": resolve_llama_binary("llama-server"),
        "llama_bench_bin": resolve_llama_binary("llama-bench"),
    }

    if shutil.which("nvidia-smi"):
        try:
            proc = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=3.0,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                first = proc.stdout.strip().splitlines()[0]
                parts = [p.strip() for p in first.split(",", 1)]
                info["gpu_name"] = parts[0]
                if len(parts) > 1 and parts[1].isdigit():
                    info["vram_mb"] = int(parts[1])
        except (OSError, subprocess.TimeoutExpired):
            pass

    return info


def check_wsl_memory_warning(info: dict[str, Any]) -> str | None:
    """Warn if running under WSL2 with less than 11 GB RAM exposed."""
    if not info.get("is_wsl"):
        return None
    ram_gb = float(info.get("ram_gb") or 0.0)
    if ram_gb <= 0 or ram_gb >= 11.0:
        return None
    return (
        f"WSL2 only sees {ram_gb:.1f} GB RAM (default 50% host cap). "
        "30B MoE models require >=12 GB in WSL2. Add to C:\\Users\\<user>\\.wslconfig:\n"
        "[wsl2]\n"
        "memory=12GB\n"
        "swap=8GB\n"
        "Then run `wsl --shutdown` in PowerShell."
    )


def parse_llama_bench_json(raw: str) -> tuple[float, float]:
    """Parse llama-bench `-o json` output into (prompt_tps, gen_tps)."""
    if not raw.strip():
        return 0.0, 0.0
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return 0.0, 0.0
    if not isinstance(data, list):
        return 0.0, 0.0

    prompt_tps = 0.0
    gen_tps = 0.0
    for row in data:
        if not isinstance(row, dict):
            continue
        avg_ts = float(row.get("avg_ts") or 0.0)
        n_prompt = int(row.get("n_prompt") or 0)
        n_gen = int(row.get("n_gen") or 0)
        if n_prompt > 0 and n_gen == 0:
            prompt_tps = max(prompt_tps, avg_ts)
        elif n_gen > 0 and n_prompt == 0:
            gen_tps = max(gen_tps, avg_ts)
        elif avg_ts > 0 and gen_tps == 0.0:
            gen_tps = avg_ts
    return round(prompt_tps, 2), round(gen_tps, 2)


def select_best_candidate(results: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Pick the successful benchmark run with highest generation tok/s."""
    successful = [r for r in results if r.get("ok") and float(r.get("gen_tps") or 0.0) > 0]
    if not successful:
        return None
    return max(
        successful,
        key=lambda r: (
            float(r.get("gen_tps") or 0.0),
            float(r.get("prompt_tps") or 0.0),
            -int(r.get("n_cpu_moe") or 0),
        ),
    )


def sweep_moe_offload(
    model_path: Path,
    candidates: list[int],
    *,
    threads: int = 6,
    timeout: int = 180,
) -> list[dict[str, Any]]:
    """Run llama-bench across candidate --n-cpu-moe values and return measurements."""
    env = with_wsl_cuda_env()
    bench_bin = resolve_llama_binary("llama-bench", env)
    results: list[dict[str, Any]] = []

    for n_cpu_moe in candidates:
        cmd = [
            bench_bin,
            "-m",
            str(model_path),
            "-fa",
            "1",
            "-ctk",
            "q8_0",
            "-ctv",
            "q8_0",
            "-t",
            str(threads),
            "-p",
            "512",
            "-n",
            "128",
            "-r",
            "1",
            "-o",
            "json",
        ]
        if n_cpu_moe > 0:
            cmd.extend(["--n-cpu-moe", str(n_cpu_moe)])
        # Mirror serve.py LLAMA_NO_MMAP so tuning measures the RAM-resident load mode.
        if env.get("LLAMA_NO_MMAP", "").strip().lower() in ("1", "true", "yes"):
            cmd.extend(["-lm", "none"])

        try:
            proc = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            results.append(
                {
                    "n_cpu_moe": n_cpu_moe,
                    "ok": False,
                    "prompt_tps": 0.0,
                    "gen_tps": 0.0,
                    "error": str(exc),
                }
            )
            continue

        if proc.returncode != 0:
            err_tail = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip().splitlines()[-1]
            results.append(
                {
                    "n_cpu_moe": n_cpu_moe,
                    "ok": False,
                    "prompt_tps": 0.0,
                    "gen_tps": 0.0,
                    "error": err_tail[:180],
                }
            )
            continue

        pp_tps, tg_tps = parse_llama_bench_json(proc.stdout)
        results.append(
            {
                "n_cpu_moe": n_cpu_moe,
                "ok": tg_tps > 0,
                "prompt_tps": pp_tps,
                "gen_tps": tg_tps,
                "error": "" if tg_tps > 0 else "no benchmark rows parsed",
            }
        )

    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check hardware readiness and tune llama.cpp --n-cpu-moe offload"
    )
    parser.add_argument("--model", type=Path, help="Path to GGUF model file to benchmark")
    parser.add_argument(
        "--moe-values",
        default="0,16,20,24,28,32",
        help="Comma-separated --n-cpu-moe values to test (0 omits the flag)",
    )
    parser.add_argument("--ctx", type=int, default=16384, help="Target context size for model.env")
    parser.add_argument("--threads", type=int, default=6, help="CPU threads for llama-bench/server")
    parser.add_argument("--alias", default="local-coder", help="Model alias for llama-server")
    parser.add_argument(
        "--timeout",
        type=int,
        default=600,
        help="Per-candidate llama-bench timeout in seconds (30B GGUF cold loads can exceed 180s)",
    )
    parser.add_argument(
        "--write-env",
        action="store_true",
        help="Write optimal configuration to ~/.config/llama-server/model.env",
    )
    args = parser.parse_args(argv)

    info = detect_system_info()
    print("Local LLM Hardware & Binary Check")
    print(f"  RAM detected      : {info['ram_gb']:.2f} GB (WSL={info['is_wsl']})")
    if info["gpu_name"]:
        print(f"  GPU detected      : {info['gpu_name']} ({info['vram_mb']} MB VRAM)")
    else:
        print("  GPU detected      : none / nvidia-smi unavailable")
    print(f"  llama-server bin  : {info['llama_server_bin']}")
    print(f"  llama-bench bin   : {info['llama_bench_bin']}")

    wsl_warn = check_wsl_memory_warning(info)
    if wsl_warn:
        print(f"\n[WARNING] {wsl_warn}")

    if not args.model:
        return 0

    model_path = args.model.expanduser().resolve()
    if not model_path.is_file():
        sys.stderr.write(f"Model file not found: {model_path}\n")
        return 2

    candidates = [int(x.strip()) for x in args.moe_values.split(",") if x.strip()]
    print(f"\nBenchmarking {model_path.name} across --n-cpu-moe={candidates} ...")
    results = sweep_moe_offload(model_path, candidates, threads=args.threads, timeout=args.timeout)

    for r in results:
        if r["ok"]:
            print(
                f"  n_cpu_moe={r['n_cpu_moe']:2d} -> "
                f"prompt={r['prompt_tps']:7.2f} tok/s | gen={r['gen_tps']:6.2f} tok/s"
            )
        else:
            print(f"  n_cpu_moe={r['n_cpu_moe']:2d} -> FAILED ({r['error']})")

    best = select_best_candidate(results)
    if not best:
        sys.stderr.write("No benchmark configuration succeeded.\n")
        return 1

    print(
        f"\nRecommended setting: --n-cpu-moe={best['n_cpu_moe']} "
        f"(gen={best['gen_tps']:.2f} tok/s, prompt={best['prompt_tps']:.2f} tok/s)"
    )

    if args.write_env:
        env_path = Path(os.environ.get("LLAMA_MODEL_ENV") or MODEL_ENV_FILE).expanduser()
        env_values = {
            "LLAMA_MODEL_PATH": str(model_path),
            "LLAMA_ALIAS": args.alias,
            "LLAMA_HOST": "127.0.0.1",
            "LLAMA_PORT": "8080",
            "LLAMA_NGL": "99",
            "LLAMA_CTX_SIZE": str(args.ctx),
            "LLAMA_PARALLEL": "1",
            "LLAMA_CACHE_TYPE_K": "q8_0",
            "LLAMA_CACHE_TYPE_V": "q8_0",
            "LLAMA_CACHE_REUSE": "256",
            "LLAMA_THREADS": str(args.threads),
            "LLAMA_N_CPU_MOE": str(best["n_cpu_moe"]),
        }
        if os.environ.get("LLAMA_NO_MMAP", "").strip().lower() in ("1", "true", "yes"):
            env_values["LLAMA_NO_MMAP"] = "1"
        write_env_file(
            env_path,
            env_values,
            header=f"Generated by bench.py (gen={best['gen_tps']} tok/s, prompt={best['prompt_tps']} tok/s)",
        )
        print(f"Wrote {env_path}. Start server with: systemctl --user restart llama-server.service")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
