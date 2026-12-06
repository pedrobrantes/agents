---
name: google-adk
description: Guide for architecting, testing, and deploying code-first multi-agent systems with Google Agent Development Kit (ADK), SkillToolset, A2A integration, and knowing when to choose ADK vs Genkit.
---

# Google Agent Development Kit (ADK)

ADK (`https://adk.dev/`) is Google's code-first, Apache 2.0 framework for engineering modular multi-agent applications in Python, TypeScript, Go, Java, and Kotlin with explicit state, guardrails, evaluation, and native MCP/A2A interoperability.

## ADK vs Genkit Decision Guide

| Criterion | Choose Google ADK | Choose Genkit (`genkit.dev`) |
| :--- | :--- | :--- |
| Primary shape | Hierarchical multi-agent orchestration, delegation, A2A meshes | App backends with AI flows, RAG endpoints, Firebase/Cloud Run triggers |
| Abstraction focus | Agents, `SequentialAgent`/`ParallelAgent`/`LoopAgent`, `SkillToolset`, evals | Flows, prompt templates (Dotprompt), multi-model plugin routing |
| Language strength | Python-first parity + TS, Go, Java, Kotlin | TypeScript-first + Go, Python, Dart |

## Core Architecture Patterns

- **Structured Orchestration:** Separate deterministic workflow agents (sequential, parallel, loop) from LLM-driven routing agents so control flow stays testable.
- **Progressive Knowledge (`SkillToolset`):** Keep system prompts lean by loading external `SKILL.md` directories on demand instead of injecting full manuals upfront.
- **State & Context Hygiene:** Scope state explicitly (`session`, `user`, `app`, `temp:` prefixes) and isolate sensitive credentials inside tool implementations rather than prompt state.
- **Protocol Interop:** Wrap local tools via MCP toolsets and expose or consume remote agents via `google-adk[a2a]`.

## Workflow

1. Inspect the workspace language and local lockfiles before choosing ADK vs Genkit.
2. Design tool boundaries as pure, typed functions with clear docstrings and explicit error returns.
3. Add deterministic unit tests for tools plus ADK trajectory/response evaluation suites before deployment.
4. Wire OpenTelemetry GenAI spans so local and production runs emit identical traces.

## Live Documentation Protocol

APIs evolve rapidly between minor releases; always fetch current syntax before writing ADK or Genkit code:
1. Query `google-developer-knowledge` MCP (`search_documents` for `"Agent Development Kit"` or `"Genkit"`).
2. Query `context7` MCP (`google/adk-python`) or read `https://adk.dev/llms.txt` / `https://genkit.dev/llms.txt`.
3. Inspect the installed package version (`uv pip show google-adk` or `package.json`) and match signatures strictly.
