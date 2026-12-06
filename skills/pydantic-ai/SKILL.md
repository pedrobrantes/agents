---
name: pydantic-ai
description: Guide for building type-safe Python AI agents with PydanticAI, dependency injection, strict Pydantic output validation, OpenTelemetry tracing, and local llama-server compatibility.
---

# PydanticAI Type-Safe Python Agents

PydanticAI (`https://ai.pydantic.dev/`) brings FastAPI-style ergonomics to Python agents: static type checking across `Agent[DepsT, OutputT]`, explicit dependency injection via `RunContext`, and automatic retry-on-validation-failure for structured outputs.

## Core Design Patterns

- **Explicit Typing:** Parameterize agents cleanly (`Agent[AppDeps, ResultSchema]`) so `mypy`/`pyright` verify dependency access inside tools and callers receive validated Pydantic models instead of raw strings.
- **Dependency Injection via `RunContext`:** Pass DB connections, HTTP clients, and user context in `deps` at runtime (`agent.run(prompt, deps=...)`) instead of module globals, enabling trivial `TestModel` and mock testing.
- **Validated Tool Loops:** When a model fails schema validation or raises `ModelRetry`, PydanticAI feeds concise validation errors back to the model up to a bounded retry limit.
- **Local `llama-server` Wiring:** Point PydanticAI's OpenAI-compatible provider at `http://127.0.0.1:8080/v1` (model `local-coder`) to develop and run 24/7 tasks locally without cloud API cost.

## Workflow

1. Define Pydantic `BaseModel` schemas with `Field(description=...)` before writing prompts.
2. Register minimal tools on the agent; validate external inputs strictly before performing side effects.
3. Write unit tests using PydanticAI's built-in testing models (`TestModel`, `FunctionModel`) so tests run offline in milliseconds.
4. Enable `Agent.instrument_all()` (OpenTelemetry GenAI compatible) to capture traces locally or in production.

## Live Documentation Protocol

PydanticAI iterates quickly across model providers and output APIs:
1. Query `context7` MCP (`pydantic/pydantic-ai`) or read `https://pydantic.dev/pydantic-ai/llms.txt`.
2. Check installed package version (`uv pip show pydantic-ai`) and inspect current provider classes (`OpenAIChatModel` / `OpenAIProvider` / `GoogleModel`) before coding.
3. Never mix older `result_type` conventions with current `output_type` conventions without checking the installed version.
