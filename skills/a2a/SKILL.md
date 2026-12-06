---
name: a2a
description: Guide for designing, exposing, and consuming Agent2Agent (A2A v1.0) interoperable multi-agent systems alongside MCP tools and A2UI user interfaces.
---

# Agent2Agent (A2A) Protocol

A2A is a Linux Foundation (AAIF) open standard originally contributed by Google that enables independent agents to discover capabilities, negotiate modalities, and delegate long-running tasks across trust boundaries without sharing internal memory or prompts.

## Architectural Triad

```mermaid
flowchart LR
    USER["User Client"] <-->|"A2UI (Declarative UI)"| ORCH["Orchestrator Agent"]
    ORCH <-->|"A2A v1.0 (Agent Cards + Tasks)"| REMOTE["Remote Specialist Agent"]
    ORCH <-->|"MCP (Tools + Resources)"| TOOLS["Local Tools / Data Sources"]
```

- **MCP:** Connects an agent downward to tools, databases, and local context.
- **A2A:** Connects an agent outward to opaque remote agents across frameworks and clouds.
- **A2UI:** Streams safe native UI surfaces from any agent back to the client.

## Core Invariants

- **Discovery via Agent Card:** Every A2A server publishes `/.well-known/agent-card.json` declaring `capabilities`, `skills` (`AgentSkill`), `defaultInputModes`, `defaultOutputModes`, and `securitySchemes`.
- **Task Lifecycle:** Treat delegations as stateful tasks (`submitted`, `working`, `input-required`, `completed`, `failed`, `canceled`) supporting synchronous RPC, SSE streaming, or async push webhooks.
- **Opaque Execution:** Never couple orchestrators to a remote agent's framework internals (ADK, LangGraph, PydanticAI, CrewAI); exchange only typed Artifacts and Parts (`text`, `file`, `data`).

## Workflow

1. Define narrow `AgentSkill` entries with clear input/output media types (`application/json`, `application/a2ui+json`).
2. Expose an Agent Card behind explicit auth (`oauth2`, `bearer`, or `apiKey`) and validate request scopes per skill.
3. Prefer streaming (SSE) or push notifications over polling for tasks longer than a few seconds.
4. Forward remote `application/a2ui+json` artifacts only after verifying them against the host client's `catalog.json`.

## Live Documentation Protocol

Never hardcode SDK method signatures or JSON-RPC paths from memory:
1. Query `google-developer-knowledge` MCP (`search_documents` for `"A2A Agent2Agent"` or `"google-adk[a2a]"`).
2. Query `context7` MCP (`a2aproject/A2A`) or fetch `https://raw.githubusercontent.com/a2aproject/A2A/main/llms.txt`.
3. Cross-check against `https://a2a-protocol.org/` and installed SDK packages in the project.
