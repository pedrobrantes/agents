#!/usr/bin/env python3
"""Zero-dependency A2UI v1.0 JSON/JSONL stream validator (Python 3 stdlib only).

Usage:
    python3 validate_a2ui.py path/to/stream.jsonl
    cat payload.json | python3 validate_a2ui.py -
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

AGENT_TO_RENDERER_KEYS: frozenset[str] = frozenset(
    {
        "createSurface",
        "updateComponents",
        "updateDataModel",
        "deleteSurface",
        "callRendererFunction",
        "agentFunctionResponse",
    }
)

RENDERER_TO_AGENT_KEYS: frozenset[str] = frozenset(
    {
        "action",
        "callAgentFunction",
        "rendererFunctionResponse",
        "error",
    }
)

ALL_PAYLOAD_KEYS: frozenset[str] = AGENT_TO_RENDERER_KEYS | RENDERER_TO_AGENT_KEYS

BASIC_CATALOG_COMPONENTS: frozenset[str] = frozenset(
    {
        # Layout (7)
        "Row",
        "Column",
        "List",
        "Card",
        "Tabs",
        "Modal",
        "Divider",
        # Display & Media (5)
        "Text",
        "Image",
        "Icon",
        "Video",
        "AudioPlayer",
        # Inputs & Interactive Controls (6)
        "Button",
        "TextField",
        "CheckBox",
        "ChoicePicker",
        "Slider",
        "DateTimeInput",
    }
)

_HTML_TAG_RE = re.compile(r"<\s*/?\s*(?:script|iframe|div|span|html|body|svg|img|style)\b", re.IGNORECASE)


def _check_dynamic_bindings(obj: Any, prefix: str, errors: list[str]) -> None:
    """Recursively validate @path and @call bindings inside component trees."""
    if isinstance(obj, dict):
        if "@path" in obj:
            val = obj["@path"]
            if not isinstance(val, str) or not val.startswith("/"):
                errors.append(f"{prefix}: '@path' must be a JSON Pointer string starting with '/', got {val!r}")
        if "@call" in obj:
            val = obj["@call"]
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{prefix}: '@call' must be a non-empty function name string, got {val!r}")
        for k, v in obj.items():
            _check_dynamic_bindings(v, f"{prefix}.{k}", errors)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _check_dynamic_bindings(item, f"{prefix}[{idx}]", errors)


def _validate_components(
    components: Any,
    *,
    prefix: str,
    catalog_id: str,
    known_ids: set[str],
    errors: list[str],
    warnings: list[str],
) -> None:
    if not isinstance(components, list):
        errors.append(f"{prefix}: 'components' must be a list")
        return

    is_basic_catalog = "basic/catalog.json" in catalog_id
    batch_ids: set[str] = set()
    child_refs: list[tuple[str, str]] = []

    for idx, comp in enumerate(components):
        c_prefix = f"{prefix}.components[{idx}]"
        if not isinstance(comp, dict):
            errors.append(f"{c_prefix}: component entry must be a JSON object")
            continue

        comp_id = comp.get("id")
        comp_type = comp.get("component")
        if not isinstance(comp_id, str) or not comp_id.strip():
            errors.append(f"{c_prefix}: missing non-empty string 'id'")
        elif comp_id in batch_ids:
            errors.append(f"{c_prefix}: duplicate component id '{comp_id}' in same message")
        else:
            batch_ids.add(comp_id)
            known_ids.add(comp_id)

        if not isinstance(comp_type, str) or not comp_type.strip():
            errors.append(f"{c_prefix}: missing non-empty string 'component'")
        else:
            if _HTML_TAG_RE.search(comp_type):
                errors.append(f"{c_prefix}: HTML/script tag rejected in component name '{comp_type}'")
            elif is_basic_catalog and comp_type not in BASIC_CATALOG_COMPONENTS:
                warnings.append(
                    f"{c_prefix}: component '{comp_type}' is not in the 18-primitive Basic Catalog"
                )

        children = comp.get("children")
        if children is not None:
            if isinstance(children, list):
                for ch_idx, ch in enumerate(children):
                    if isinstance(ch, str):
                        child_refs.append((f"{c_prefix}.children[{ch_idx}]", ch))
                    else:
                        errors.append(
                            f"{c_prefix}.children[{ch_idx}]: children must be flat string IDs, got {type(ch).__name__}"
                        )
            else:
                errors.append(f"{c_prefix}.children: must be a list of component IDs")

        _check_dynamic_bindings(comp, c_prefix, errors)

    for ref_loc, target_id in child_refs:
        if target_id not in known_ids:
            errors.append(f"{ref_loc}: dangling child reference '{target_id}' not defined in surface")


def validate_envelopes(envelopes: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """Validate a sequence of A2UI v1.0 JSON envelopes. Returns (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    surfaces: dict[str, dict[str, Any]] = {}

    if not envelopes:
        errors.append("Input contains no A2UI envelopes.")
        return errors, warnings

    for idx, env in enumerate(envelopes):
        prefix = f"envelope[{idx}]"
        if not isinstance(env, dict):
            errors.append(f"{prefix}: expected JSON object")
            continue

        version = env.get("version")
        if version != "1.0":
            errors.append(f"{prefix}: expected version '1.0', got {version!r}")

        present_keys = [k for k in env.keys() if k in ALL_PAYLOAD_KEYS]
        if len(present_keys) != 1:
            errors.append(
                f"{prefix}: must contain exactly one A2UI payload key from {sorted(ALL_PAYLOAD_KEYS)}, got {present_keys}"
            )
            continue

        payload_key = present_keys[0]
        payload = env.get(payload_key)
        if not isinstance(payload, dict):
            errors.append(f"{prefix}.{payload_key}: payload must be a JSON object")
            continue

        if payload_key == "createSurface":
            sid = payload.get("surfaceId")
            cid = payload.get("catalogId")
            if not isinstance(sid, str) or not sid.strip():
                errors.append(f"{prefix}.createSurface: missing non-empty 'surfaceId'")
                continue
            if not isinstance(cid, str) or not cid.strip():
                errors.append(f"{prefix}.createSurface: missing non-empty 'catalogId'")
                cid = ""
            surface_state = surfaces.setdefault(sid, {"catalogId": cid, "ids": set()})
            surface_state["catalogId"] = cid
            if "components" in payload:
                _validate_components(
                    payload["components"],
                    prefix=f"{prefix}.createSurface",
                    catalog_id=cid,
                    known_ids=surface_state["ids"],
                    errors=errors,
                    warnings=warnings,
                )

        elif payload_key == "updateComponents":
            sid = payload.get("surfaceId")
            if not isinstance(sid, str) or not sid.strip():
                errors.append(f"{prefix}.updateComponents: missing non-empty 'surfaceId'")
                continue
            if sid not in surfaces:
                warnings.append(f"{prefix}.updateComponents: surface '{sid}' updated before createSurface in stream")
            surface_state = surfaces.setdefault(sid, {"catalogId": "", "ids": set()})
            _validate_components(
                payload.get("components"),
                prefix=f"{prefix}.updateComponents",
                catalog_id=surface_state["catalogId"],
                known_ids=surface_state["ids"],
                errors=errors,
                warnings=warnings,
            )

        elif payload_key == "updateDataModel":
            sid = payload.get("surfaceId")
            path_val = payload.get("path", "/")
            if not isinstance(sid, str) or not sid.strip():
                errors.append(f"{prefix}.updateDataModel: missing non-empty 'surfaceId'")
            if not isinstance(path_val, str) or not path_val.startswith("/"):
                errors.append(f"{prefix}.updateDataModel: 'path' must start with '/', got {path_val!r}")

        elif payload_key == "deleteSurface":
            sid = payload.get("surfaceId")
            if not isinstance(sid, str) or not sid.strip():
                errors.append(f"{prefix}.deleteSurface: missing non-empty 'surfaceId'")
            else:
                surfaces.pop(sid, None)

        elif payload_key == "action":
            sid = payload.get("surfaceId")
            name = payload.get("name")
            if not isinstance(sid, str) or not sid.strip():
                errors.append(f"{prefix}.action: missing non-empty 'surfaceId'")
            if not isinstance(name, str) or not name.strip():
                errors.append(f"{prefix}.action: missing non-empty 'name'")

        elif payload_key == "callAgentFunction":
            for req_key in ("functionCallId", "surfaceId", "name"):
                val = payload.get(req_key)
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"{prefix}.callAgentFunction: missing non-empty '{req_key}'")

        elif payload_key == "callRendererFunction":
            for req_key in ("functionCallId", "surfaceId", "name"):
                val = payload.get(req_key)
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"{prefix}.callRendererFunction: missing non-empty '{req_key}'")

    return errors, warnings


def parse_input(raw_text: str) -> list[dict[str, Any]]:
    """Parse JSON object, JSON array, or JSONL stream into a list of envelope dicts."""
    stripped = raw_text.strip()
    if not stripped:
        return []

    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return [parsed]
        if isinstance(parsed, list):
            return parsed
        raise ValueError("Top-level JSON must be an object or array of envelopes.")
    except json.JSONDecodeError:
        envelopes: list[dict[str, Any]] = []
        for lineno, line in enumerate(stripped.splitlines(), start=1):
            ln = line.strip()
            if not ln:
                continue
            try:
                obj = json.loads(ln)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {lineno}: {exc}") from exc
            envelopes.append(obj)
        return envelopes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate A2UI v1.0 JSON/JSONL envelopes")
    parser.add_argument("input", help="Path to .json / .jsonl file, or '-' for stdin")
    args = parser.parse_args(argv)

    if args.input == "-":
        raw_text = sys.stdin.read()
    else:
        path = Path(args.input).expanduser()
        if not path.is_file():
            sys.stderr.write(f"File not found: {path}\n")
            return 2
        raw_text = path.read_text(encoding="utf-8", errors="replace")

    try:
        envelopes = parse_input(raw_text)
    except ValueError as exc:
        sys.stderr.write(f"Parse error: {exc}\n")
        return 1

    errors, warnings = validate_envelopes(envelopes)
    for w in warnings:
        print(f"[WARNING] {w}", file=sys.stderr)
    for e in errors:
        print(f"[ERROR] {e}", file=sys.stderr)

    if errors:
        print(f"Validation failed: {len(errors)} error(s), {len(warnings)} warning(s).", file=sys.stderr)
        return 1

    print(f"A2UI v1.0 valid ({len(envelopes)} envelope(s), {len(warnings)} warning(s)).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
