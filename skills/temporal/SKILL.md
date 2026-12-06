---
name: temporal
description: Guide for building fault-tolerant, 24/7 agentic workflows using Temporal durable execution, separating deterministic Workflows from retryable Activities, Signals, and Updates.
---

# Temporal Durable Execution for AI Agents

Temporal turns long-running, failure-prone agent loops into crash-proof state machines by recording event history so workflows automatically resume from the last completed step after API rate limits, timeouts, or process restarts.

## Determinism Boundary

```mermaid
flowchart LR
    CLIENT["Trigger / UI"] -->|"Start / Signal / Update"| WF["Deterministic Workflow (Replay-Safe Orchestration)"]
    WF -->|"Schedule + RetryPolicy"| ACT1["Activity: LLM Inference (llama-server / API)"]
    WF -->|"Schedule + RetryPolicy"| ACT2["Activity: MCP Tool / Side Effect"]
    WF -->|"Wait for Human Signal"| GATE["Approval Checkpoint (Zero Compute Wait)"]
```

- **Workflows MUST stay deterministic:** Never perform raw network I/O, non-deterministic `random()`, wall-clock `datetime.now()`, or filesystem writes inside Workflow code; replay requires identical execution paths.
- **Activities own side effects:** Wrap every LLM call, database write, MCP tool invocation, and HTTP request in an Activity configured with explicit `start_to_close_timeout` and exponential backoff `RetryPolicy`.
- **Heartbeats for slow inference:** Emit Activity heartbeats during long local LLM generations or batch jobs so Temporal distinguishes active work from dead workers.
- **Human-in-the-Loop:** Model approvals and clarifications as Signals or synchronous Updates rather than polling loops.

## Local Development Workflow

1. Verify local CLI: run `temporal --version` (installed via Nix `temporal-cli`).
2. Start a zero-dependency local dev server with UI: `temporal server start-dev`.
3. Keep Activity payloads small; pass references (file URIs, DB keys, artifact paths) instead of multi-megabyte transcripts through Temporal history.
4. Separate worker task queues by capability (`gpu-llm-queue`, `io-tools-queue`).

## Live Documentation Protocol

1. Query `context7` MCP (`temporal`) or read `https://docs.temporal.io/llms.txt` for Python/TypeScript/Go SDK signatures (`@workflow.defn`, `@activity.defn`, `Workflow.executeActivity`).
2. Run `temporal --help` or `temporal <subcommand> --help` to verify exact flags on the installed CLI binary.
3. Match code patterns to the installed `temporalio` / `@temporalio/client` version in the workspace lockfile.
