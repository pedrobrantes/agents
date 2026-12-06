---
name: langextract
description: Guide for structured information extraction from long unstructured documents using Google LangExtract with exact character-offset source grounding and interactive HTML audit trails.
---

# Google LangExtract

LangExtract (`https://github.com/google/langextract`) is an open-source Google Python library that uses LLMs with few-shot schemas to extract structured entities and relationships from unstructured text while grounding every extracted field back to exact character spans in the source document.

## Core Capabilities

- **Exact Source Grounding:** Maps extracted values to character intervals (`char_interval`) in the original text so downstream apps and reviewers can verify provenance rather than trusting ungrounded LLM summaries.
- **Long-Document Scalability:** Combines chunked parallel processing and multi-pass recall (`extraction_passes`) to maintain accuracy across long clinical notes, contracts, or reports.
- **Self-Contained Visual Review:** Generates standalone interactive HTML visualizations highlighting every extracted span directly in context.
- **Model Flexibility:** Supports Gemini cloud models, OpenAI-compatible endpoints, and local models (Ollama / local inference servers).

## Design & Prompting Invariants

1. **Always write concise few-shot `ExampleData`:** Define exact extraction classes and attributes via concrete `lx.data.ExampleData` pairs matching your target domain.
2. **Preserve verbatim substrings for grounding:** Instruct extraction attributes to capture exact source phrases where spans matter; avoid paraphrasing grounded fields.
3. **Export JSONL + HTML together:** Persist `.jsonl` extraction artifacts alongside generated HTML audit views whenever human review or compliance traceability is required.
4. **Never commit raw API keys:** Pass `GEMINI_API_KEY` or provider env vars at runtime, never inline in Python scripts.

## Live Documentation Protocol

1. Query `context7` MCP (`google/langextract`) or inspect `https://github.com/google/langextract` README and `docs/` before writing `lx.extract(...)` calls.
2. Verify installed package version (`uv pip show langextract`) and supported keyword arguments (`prompt_description`, `examples`, `model_id`, `extraction_passes`, `max_workers`).
