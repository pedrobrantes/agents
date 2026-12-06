---
name: opentelemetry-genai
description: Vendor-neutral observability for LLMs, MCP tools, and multi-agent loops using OpenTelemetry GenAI Semantic Conventions across OTLP backends.
---

# OpenTelemetry GenAI Semantic Conventions

Standardize traces, metrics, and events for model inference, embeddings, tool executions, and multi-agent workflows so applications stay portable across Grafana, Jaeger, Arize Phoenix, Langfuse, and Cloud Trace.

## Trace Hierarchy

```mermaid
flowchart TB
    AGENT["Span: invoke_agent (agent_name, conversation.id)"] --> CHAT["Span: chat / generate_content (gen_ai.request.model, token metrics)"]
    AGENT --> TOOL["Span: execute_tool (gen_ai.tool.name, tool.call.id)"]
    TOOL --> MCP["Span: MCP tools/call (downstream server)"]
```

## Core Invariants

- **Vendor-Neutral Attributes:** Emit canonical `gen_ai.*` attributes (`gen_ai.system`, `gen_ai.operation.name`, `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`) instead of proprietary SDK span tags.
- **Privacy by Default:** Never log raw prompts, completions, PII, or secrets onto default trace attributes in production; gate content capture behind an explicit opt-in flag and redact secrets before export.
- **Correlation Across Boundaries:** Propagate `traceparent` headers across HTTP, MCP transports, Temporal activities, and A2A agent calls so multi-agent requests share one trace ID.
- **Dual Signals:** Pair high-cardinality spans with low-cardinality OTel histograms (`gen_ai.client.token.usage`, `gen_ai.client.operation.duration`) for dashboards and cost alerts.

## Workflow

1. Instrument framework-native OTel hooks first (e.g., PydanticAI Logfire/OTel, Google ADK OTel, or Genkit telemetry).
2. Point `OTEL_EXPORTER_OTLP_ENDPOINT` at a local OTLP collector or backend during development.
3. Validate exported attribute names with `open-telemetry/semantic-conventions-genai` before building alerts or dashboards.

## Live Documentation Protocol

GenAI semantic convention attributes evolve quickly from experimental toward stable:
1. Query `context7` MCP (`open-telemetry/semantic-conventions`) for current span and metric names.
2. Check `https://opentelemetry.io/docs/specs/semconv/gen-ai/` and `open-telemetry/semantic-conventions-genai` on GitHub for breaking attribute renames.
3. Verify the exact `opentelemetry-sdk` and instrumentation package versions in the project lockfile.
