"""Shared paths, env file I/O, binary resolution, and WSL2 CUDA helpers."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "llama-server"
MODEL_ENV_FILE = CONFIG_DIR / "model.env"
TASKS_DIR = Path.home() / ".local" / "share" / "agent-tasks"
WSL_CUDA_LIB_DIR = Path("/usr/lib/wsl/lib")

_ENV_OVERRIDE_MAP: dict[str, str] = {
    "llama-server": "LLAMA_SERVER_BIN",
    "llama-bench": "LLAMA_BENCH_BIN",
}


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse a KEY=VALUE env file, ignoring blank lines and `#` comments."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values

    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, raw_val = line.split("=", 1)
        key = key.strip()
        val = raw_val.strip()
        if len(val) >= 2 and ((val[0] == val[-1] == '"') or (val[0] == val[-1] == "'")):
            val = val[1:-1]
        if key:
            values[key] = val
    return values


def write_env_file(path: Path, values: dict[str, str], header: str = "") -> None:
    """Atomically write KEY=VALUE pairs to an env file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    if header:
        for hdr_line in header.splitlines():
            lines.append(f"# {hdr_line}" if hdr_line and not hdr_line.startswith("#") else hdr_line)
    for key, val in values.items():
        if any(ch in val for ch in (" ", "\t", "#", '"', "'")):
            escaped = val.replace('"', '\\"')
            lines.append(f'{key}="{escaped}"')
        else:
            lines.append(f"{key}={val}")

    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tmp_path.replace(path)


def resolve_llama_binary(
    name: str,
    env: dict[str, str] | None = None,
    *,
    local_bin_dir: Path | None = None,
) -> str:
    """Resolve llama.cpp executable path: env override > ~/.local/bin > PATH > name."""
    env_map = os.environ if env is None else env
    override_var = _ENV_OVERRIDE_MAP.get(name, "")
    if override_var:
        explicit = env_map.get(override_var, "").strip()
        if explicit:
            return explicit

    local_dir = local_bin_dir if local_bin_dir is not None else (Path.home() / ".local" / "bin")
    local_candidate = local_dir / name
    if local_candidate.is_file() and os.access(local_candidate, os.X_OK):
        return str(local_candidate)

    found = shutil.which(name, path=env_map.get("PATH"))
    return found if found else name


def with_wsl_cuda_env(
    env: dict[str, str] | None = None,
    *,
    wsl_lib_dir: Path = WSL_CUDA_LIB_DIR,
) -> dict[str, str]:
    """Return a copy of env with /usr/lib/wsl/lib prepended to LD_LIBRARY_PATH if present."""
    merged = dict(os.environ if env is None else env)
    if wsl_lib_dir.is_dir():
        wsl_str = str(wsl_lib_dir)
        existing = merged.get("LD_LIBRARY_PATH", "")
        parts = [p for p in existing.split(":") if p] if existing else []
        if wsl_str not in parts:
            parts.insert(0, wsl_str)
        merged["LD_LIBRARY_PATH"] = ":".join(parts)
    return merged
