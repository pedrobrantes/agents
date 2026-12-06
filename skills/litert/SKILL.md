---
name: litert
description: Guide for running low-latency, offline, on-device ML and small language model inference on Android, iOS, and edge Linux with Google AI Edge LiteRT.
---

# Google AI Edge LiteRT

LiteRT (`https://ai.google.dev/edge/litert`, formerly TensorFlow Lite) is Google's high-performance runtime for running `.tflite` models and quantized small language/vision models locally across Android (Kotlin/Jetpack Compose), iOS (Swift), Flutter, and edge Linux devices.

## When to Use LiteRT vs Server `llama.cpp`

| Workload | Best Runtime | Why |
| :--- | :--- | :--- |
| Mobile/offline UI, camera/audio ML, 1B-4B SLM on phone/tablet | **LiteRT** (`CompiledModel` / MediaPipe GenAI) | Native Android NPU/GPU/XNNPACK delegates, tiny footprint, zero network |
| Desktop/WSL GPU + CPU hybrid MoE (7B-30B coding agents) | **`llama-server`** (`~/.agents/local-llm`) | Full OpenAI-compatible tool calling, KV cache reuse, large context |

## Core Engineering Invariants

- **Choose Delegates Carefully:** Target NPU/GPU delegates when supported, with automatic CPU XNNPACK fallback; always benchmark first-run initialization vs steady-state inference on real target hardware.
- **Verify Tensor Shapes & Quantization Early:** Lock model metadata (input dtype `int8`/`float32`, normalization scale/zero-point, sequence length) in tests alongside the `.tflite` artifact.
- **Lifecycle & Memory Management:** Close/release interpreter or `CompiledModel` buffers cleanly across Android Activity/ViewModel lifecycles so background tabs do not trigger OOM kills.
- **Keep Model Assets Out of Git Bloat:** Download `.tflite` / `.task` bundles via build-time fetch or on-demand delivery rather than committing multi-hundred-MB binaries directly into Git history.

## Live Documentation Protocol

LiteRT migrated from legacy `Interpreter` APIs to modern `CompiledModel` and Next-Gen NPU tooling:
1. Query `google-developer-knowledge` MCP (`search_documents` for `"LiteRT CompiledModel"` or `"AI Edge LiteRT"`).
2. Query `context7` MCP (`google-ai-edge/LiteRT`) and check `https://ai.google.dev/edge/litert` for current Maven (`com.google.ai.edge.litert`), Swift SPM, and Python `ai-edge-litert` artifacts.
