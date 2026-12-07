---
name: langgraph
description: Guide for building stateful, cyclic, and human-in-the-loop multi-agent workflows with LangGraph, durable checkpointing, MCP adapters, OpenTelemetry tracing, and knowing when to choose LangGraph vs Google ADK or PydanticAI.
---

# LangGraph Stateful Agent Workflows

LangGraph (`https://langchain-ai.github.io/langgraph/`, MIT license) is a low-level, graph-based orchestration runtime (Python and TypeScript) for cyclic multi-agent workflows that require explicit state reducers, durable step-by-step checkpointing, time-travel replay, and native human-in-the-loop `interrupt()` / `resume` semantics.

## Decision Guide: LangGraph vs Google ADK vs PydanticAI

| Criterion | Choose LangGraph | Choose Google ADK | Choose PydanticAI |
| :--- | :--- | :--- | :--- |
| Primary shape | Cyclic state machines, branching graphs, step-level checkpointing and replay | Hierarchical multi-agent systems, `SkillToolset`, native A2A + `adk eval` | Lean, type-safe single-agent Python services (`Agent[DepsT, OutputT]`) |
| Human-in-the-loop | First-class `interrupt()` + `Command(resume=...)` backed by checkpointers | Callbacks, confirmation tools, or Temporal integration | Deferred tools or Temporal durable execution |
| Ecosystem fit | Deep LangChain/MCP tool ecosystem; self-hosted Postgres/SQLite checkpointers | Google/Gemini-first, multi-language, A2A + MCP + OTel native | FastAPI-style Python ergonomics, minimal abstractions |

## Core Architecture Patterns

- **Explicit Typed State & Reducers:** Define graph state with `TypedDict` or Pydantic models and explicit `Annotated[..., reducer]` annotations (e.g. `add_messages`) so parallel branches merge deterministically without clobbering keys.
- **Durable Checkpointing & Threads:** Use `InMemorySaver` only for tests; use persistent checkpointers (`SqliteSaver` for local/single-node, `PostgresSaver` for production) keyed by `configurable.thread_id` so graphs survive restarts and support time-travel inspection.
- **Human-in-the-Loop (`interrupt` / `Command`):** Pause execution cleanly inside nodes using `interrupt(payload)` and resume with `Command(resume=...)` instead of ad-hoc polling loops. Keep side effects idempotent before/after `interrupt()` because nodes re-execute from the start on resume.
- **Decoupled Tools & Models (Zero Lock-In):**
  - Consume external tools via MCP (`langchain-mcp-adapters`) rather than tightly coupled custom wrappers.
  - Keep model providers swappable (`init_chat_model` / OpenAI-compatible endpoint pointing to local `llama-server` at `http://127.0.0.1:8080/v1` or Google Gemini via `langchain-google-genai`).
  - Prefer vendor-neutral OpenTelemetry (`gen_ai.*`) exporters instead of locking observability exclusively to LangSmith.

## Workflow

1. Model the state schema and deterministic transition edges before writing prompts or tool nodes.
2. Separate pure deterministic nodes (validation, routing, formatting) from LLM nodes so control flow can be unit-tested offline.
3. Bound every cyclic edge with an explicit `recursion_limit` and retry counter in state to prevent infinite loops.
4. Test graphs offline using fake/scripted chat models and `InMemorySaver`, verifying checkpoint state, `interrupt()` pauses, and `Command(resume=...)` transitions.

## Live Documentation Protocol

LangGraph APIs evolve quickly across minor and major releases (including prebuilt helpers and checkpointer packages):
1. Query `context7` MCP (`langchain-ai/langgraph`) or read `https://langchain-ai.github.io/langgraph/llms.txt` (or `https://langchain-ai.github.io/langgraphjs/llms.txt` for TypeScript).
2. Inspect the installed package versions (`uv pip show langgraph langgraph-checkpoint`) before writing code.
3. Verify current import paths for checkpointers, `interrupt`/`Command`, and prebuilt agent helpers rather than relying on deprecated `v0.x` patterns.
