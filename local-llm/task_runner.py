#!/usr/bin/env python3
"""Safe 24/7 worktree task queue runner for opencode + local/cloud fallback."""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

LOCAL_LLM_ROOT = Path(__file__).resolve().parent
if str(LOCAL_LLM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOCAL_LLM_ROOT))

from config import TASKS_DIR  # noqa: E402

DEFAULT_MODEL = "llama-local/local-coder"
DEFAULT_LLAMA_URL = "http://127.0.0.1:8080"
DEFAULT_TIMEOUT_SEC = 900
DEFAULT_VERIFY_TIMEOUT_SEC = 300


class LocalUnavailableError(RuntimeError):
    """Raised when local inference is required but the server is down."""


def _tasks_dir() -> Path:
    override = os.environ.get("AGENT_TASKS_DIR")
    return Path(override).expanduser() if override else TASKS_DIR


def _ensure_layout(base: Path) -> dict[str, Path]:
    dirs = {
        name: base / name
        for name in ("inbox", "running", "done", "failed", "logs", "worktrees")
    }
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    return dirs


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", text.strip().lower()).strip("-")
    return slug[:36] or "task"


def is_local_server_healthy(base_url: str = DEFAULT_LLAMA_URL, timeout: float = 1.5) -> bool:
    """Return True if llama-server responds with HTTP 200 on /health."""
    url = base_url.rstrip("/") + "/health"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return 200 <= getattr(resp, "status", 200) < 300
    except (urllib.error.URLError, OSError, ValueError):
        return False


def fallback_chain(task: dict[str, Any]) -> list[str]:
    """Ordered fallback models from the comma-separated fallback_model field."""
    raw = str(task.get("fallback_model") or "")
    return [m.strip() for m in raw.split(",") if m.strip()]


def select_model(task: dict[str, Any], local_healthy: bool) -> tuple[str, bool]:
    """Select active model and whether fallback was triggered."""
    primary = str(task.get("model") or DEFAULT_MODEL)
    chain = fallback_chain(task)
    allow_fallback = bool(task.get("allow_fallback", False))

    if primary.startswith("llama-local/") and not local_healthy:
        if allow_fallback and chain:
            return chain[0], True
        raise LocalUnavailableError(
            f"Local llama-server unavailable for '{primary}' and fallback disabled."
        )
    return primary, False


def add_task(
    *,
    repo: Path,
    prompt: str,
    model: str = DEFAULT_MODEL,
    fallback_model: str = "",
    allow_fallback: bool = False,
    verify_cmd: str = "",
    base_branch: str = "HEAD",
    timeout_sec: int = DEFAULT_TIMEOUT_SEC,
    task_id: str | None = None,
) -> Path:
    """Enqueue a task JSON file into inbox/."""
    dirs = _ensure_layout(_tasks_dir())
    now = datetime.now(timezone.utc)
    if not task_id:
        stamp = now.strftime("%Y%m%d-%H%M%S")
        task_id = f"{stamp}-{_slugify(prompt[:40])}"

    payload = {
        "id": task_id,
        "created_at": now.isoformat(timespec="seconds"),
        "repo": str(repo.expanduser().resolve()),
        "base_branch": base_branch,
        "prompt": prompt,
        "model": model,
        "fallback_model": fallback_model,
        "allow_fallback": allow_fallback,
        "verify_cmd": verify_cmd,
        "timeout_sec": timeout_sec,
    }
    dest = dirs["inbox"] / f"{task_id}.json"
    dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return dest


def _run_git(repo: Path, *args: str, timeout: float = 30.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _default_opencode_executor(
    worktree: Path,
    model: str,
    prompt: str,
    task_id: str,
    timeout_sec: int,
    log_path: Path,
) -> tuple[int, str]:
    oc_bin = shutil.which("opencode") or "opencode"
    cmd = [
        oc_bin,
        "run",
        # --standalone: use a private server rooted at cwd. Without it, run
        # reuses the background daemon of the caller's session and writes
        # files relative to that session's directory instead of the clone.
        "--standalone",
        "--model",
        model,
        "--auto",
        "--archived",
        "--format",
        "json",
        "--title",
        f"task:{task_id}",
        prompt,
    ]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(worktree),
            # opencode derives its project directory from $PWD, which the
            # cwd= parameter alone does not update (it inherits the caller's).
            env={**os.environ, "PWD": str(worktree)},
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        combined = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        log_path.write_text(combined, encoding="utf-8")
        return proc.returncode, combined
    except subprocess.TimeoutExpired:
        msg = f"opencode run timed out after {timeout_sec}s"
        log_path.write_text(msg + "\n", encoding="utf-8")
        return 124, msg
    except OSError as exc:
        msg = f"Failed to execute opencode: {exc}"
        log_path.write_text(msg + "\n", encoding="utf-8")
        return 127, msg


def run_task(
    task_path: Path,
    *,
    executor: Callable[[Path, str, str, str, int, Path], tuple[int, str]] | None = None,
    health_check: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Execute one queued task inside a disposable git worktree."""
    base = _tasks_dir()
    dirs = _ensure_layout(base)
    task = json.loads(task_path.read_text(encoding="utf-8"))
    task_id = str(task["id"])
    repo = Path(task["repo"]).resolve()
    branch_name = f"agent-task/{task_id}"
    worktree_dir = dirs["worktrees"] / task_id
    log_path = dirs["logs"] / f"{task_id}.log"
    exec_fn = executor or _default_opencode_executor
    check_fn = health_check or is_local_server_healthy

    local_healthy = True
    if str(task.get("model") or DEFAULT_MODEL).startswith("llama-local/"):
        local_healthy = check_fn()

    chosen_model, used_fallback = select_model(task, local_healthy)

    running_path = dirs["running"] / task_path.name
    task_path.replace(running_path)

    start_ts = time.monotonic()
    success = False
    verify_status = "skipped"
    diff_stat = ""
    error_reason = ""
    committed = False

    try:
        if not (repo / ".git").exists() and _run_git(repo, "rev-parse", "--git-dir").returncode != 0:
            raise RuntimeError(f"Not a Git repository: {repo}")

        # Ensure stale clone dir is cleaned up if left behind by a crash.
        # NOTE: a linked git worktree is NOT used on purpose — opencode resolves
        # the project root via the git common dir and writes into the main
        # checkout. A local clone has its own repo root, so file operations
        # stay inside the disposable copy.
        if worktree_dir.exists():
            shutil.rmtree(worktree_dir, ignore_errors=True)

        base_branch = str(task.get("base_branch") or "HEAD")
        clone_proc = _run_git(repo, "clone", "--local", str(repo), str(worktree_dir))
        if clone_proc.returncode != 0:
            raise RuntimeError(f"git clone failed: {clone_proc.stderr.strip()}")
        clone_start = base_branch
        if clone_start != "HEAD" and _run_git(
            worktree_dir, "rev-parse", "--verify", "--quiet", clone_start
        ).returncode != 0:
            clone_start = f"origin/{base_branch}"
        co_proc = _run_git(worktree_dir, "checkout", "-B", branch_name, clone_start)
        if co_proc.returncode != 0:
            raise RuntimeError(f"git checkout failed: {co_proc.stderr.strip()}")

        timeout_sec = int(task.get("timeout_sec") or DEFAULT_TIMEOUT_SEC)
        primary_model = str(task.get("model") or DEFAULT_MODEL)
        attempts = [chosen_model]
        if bool(task.get("allow_fallback")):
            for m in fallback_chain(task):
                if m not in attempts:
                    attempts.append(m)
        rc, output = 1, ""
        for attempt in attempts:
            chosen_model = attempt
            if attempt != primary_model:
                used_fallback = True
            rc, output = exec_fn(worktree_dir, chosen_model, str(task["prompt"]), task_id, timeout_sec, log_path)
            if rc == 0:
                break

        if rc != 0:
            error_reason = f"opencode exited with code {rc}"
        else:
            verify_cmd = str(task.get("verify_cmd") or "").strip()
            if verify_cmd:
                v_proc = subprocess.run(
                    verify_cmd,
                    shell=True,
                    cwd=str(worktree_dir),
                    capture_output=True,
                    text=True,
                    timeout=DEFAULT_VERIFY_TIMEOUT_SEC,
                    check=False,
                )
                with log_path.open("a", encoding="utf-8") as fh:
                    fh.write(f"\n=== verify_cmd ({verify_cmd}) exit={v_proc.returncode} ===\n")
                    fh.write((v_proc.stdout or "") + (v_proc.stderr or ""))
                if v_proc.returncode == 0:
                    verify_status = "passed"
                else:
                    verify_status = f"failed (exit {v_proc.returncode})"
                    error_reason = f"Verification command failed: {verify_cmd}"

            if not error_reason:
                st_proc = _run_git(worktree_dir, "status", "--porcelain")
                if st_proc.stdout.strip():
                    _run_git(worktree_dir, "add", "-A")
                    commit_proc = _run_git(
                        worktree_dir,
                        "commit",
                        "-m",
                        f"chore(agent-task): {task_id}",
                    )
                    if commit_proc.returncode != 0:
                        error_reason = f"git commit failed: {commit_proc.stderr.strip()}"
                    else:
                        committed = True
                        diff_proc = _run_git(worktree_dir, "diff", "--stat", f"{clone_start}..{branch_name}")
                        diff_stat = diff_proc.stdout.strip()
                        fetch_proc = _run_git(repo, "fetch", str(worktree_dir), f"{branch_name}:{branch_name}")
                        if fetch_proc.returncode != 0:
                            error_reason = f"git fetch from clone failed: {fetch_proc.stderr.strip()}"
                        else:
                            success = True
                else:
                    fetch_proc = _run_git(repo, "fetch", str(worktree_dir), f"{branch_name}:{branch_name}")
                    if fetch_proc.returncode != 0:
                        error_reason = f"git fetch from clone failed: {fetch_proc.stderr.strip()}"
                    else:
                        success = True

    except Exception as exc:
        error_reason = str(exc)
    finally:
        if worktree_dir.exists():
            shutil.rmtree(worktree_dir, ignore_errors=True)

    duration_sec = round(time.monotonic() - start_ts, 2)
    target_dir = dirs["done"] if success else dirs["failed"]
    final_task_path = target_dir / running_path.name
    running_path.replace(final_task_path)

    log_tail = ""
    if log_path.is_file():
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        log_tail = "\n".join(lines[-25:])

    report_lines = [
        f"# Agent Task Report: {task_id}",
        "",
        f"- Status: {'DONE' if success else 'FAILED'}",
        f"- Repo: `{repo}`",
        f"- Branch: `{branch_name}` (committed={committed})",
        f"- Model: `{chosen_model}` (fallback_used={used_fallback})",
        f"- Verify: `{verify_status}`",
        f"- Duration: `{duration_sec}s`",
    ]
    if error_reason:
        report_lines.append(f"- Error: {error_reason}")
    if diff_stat:
        report_lines.extend(["", "## Diff Stat", "```text", diff_stat, "```"])
    if log_tail:
        report_lines.extend(["", "## Log Tail", "```text", log_tail, "```"])

    report_path = target_dir / f"{task_id}.report.md"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    return {
        "id": task_id,
        "success": success,
        "branch": branch_name,
        "committed": committed,
        "model": chosen_model,
        "fallback_used": used_fallback,
        "verify_status": verify_status,
        "error": error_reason,
        "report": str(report_path),
    }


def run_once(
    *,
    executor: Callable[[Path, str, str, str, int, Path], tuple[int, str]] | None = None,
    health_check: Callable[[], bool] | None = None,
) -> int:
    """Process at most one task from inbox/ under a non-blocking flock."""
    base = _tasks_dir()
    dirs = _ensure_layout(base)
    lock_file = base / "runner.lock"

    with lock_file.open("w", encoding="utf-8") as lf:
        try:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("Another agent-task runner is already active; skipping.")
            return 0

        queued = sorted(dirs["inbox"].glob("*.json"))
        if not queued:
            return 0

        task_path = queued[0]
        try:
            result = run_task(task_path, executor=executor, health_check=health_check)
        except LocalUnavailableError as exc:
            print(f"Deferred {task_path.name}: {exc}")
            return 0

        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["success"] else 1


def print_status() -> int:
    base = _tasks_dir()
    dirs = _ensure_layout(base)
    print(f"Agent Task Queue ({base})")
    for bucket in ("inbox", "running", "done", "failed"):
        items = sorted(dirs[bucket].glob("*.json"))
        print(f"  {bucket:8s}: {len(items)}")
        for item in items[-5:]:
            print(f"    - {item.stem}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Safe 24/7 git-worktree agent task queue")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_add = sub.add_parser("add", help="Enqueue a new task")
    p_add.add_argument("--repo", type=Path, default=Path.cwd(), help="Target Git repository")
    p_add.add_argument("--prompt", required=True, help="Task prompt for the agent")
    p_add.add_argument("--model", default=DEFAULT_MODEL, help="Primary model (provider/model)")
    p_add.add_argument("--fallback-model", default="", help="Comma-separated fallback model chain, tried in order on failure")
    p_add.add_argument("--allow-fallback", action="store_true", help="Allow fallback if local server is down/fails")
    p_add.add_argument("--verify", default="", help="Shell command that must pass before committing")
    p_add.add_argument("--base-branch", default="HEAD", help="Git base branch/ref for the worktree")
    p_add.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SEC, help="Task timeout in seconds")
    p_add.add_argument("--id", default="", help="Optional custom task ID")

    sub.add_parser("run-once", help="Execute the oldest queued task in an isolated worktree")
    sub.add_parser("status", help="Show queue counts and recent tasks")

    args = parser.parse_args(argv)
    if args.cmd == "add":
        created = add_task(
            repo=args.repo,
            prompt=args.prompt,
            model=args.model,
            fallback_model=args.fallback_model,
            allow_fallback=args.allow_fallback,
            verify_cmd=args.verify,
            base_branch=args.base_branch,
            timeout_sec=args.timeout,
            task_id=args.id or None,
        )
        print(f"Queued task: {created}")
        return 0
    if args.cmd == "run-once":
        return run_once()
    return print_status()


if __name__ == "__main__":
    raise SystemExit(main())
