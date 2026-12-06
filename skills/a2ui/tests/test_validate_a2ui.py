"""Unit tests for the A2UI v1.0 JSON/JSONL stream validator."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import validate_a2ui  # noqa: E402

BASIC_CATALOG = "https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json"


def test_valid_single_message_create_surface():
    payload = {
        "version": "1.0",
        "createSurface": {
            "surfaceId": "user_profile_card",
            "catalogId": BASIC_CATALOG,
            "components": [
                {"id": "root", "component": "Column", "children": ["user_name"]},
                {"id": "user_name", "component": "Text", "text": {"@path": "/name"}},
            ],
            "dataModel": {"name": "John Doe"},
        },
    }
    errors, warnings = validate_a2ui.validate_envelopes([payload])
    assert errors == []
    assert warnings == []


def test_valid_incremental_jsonl_stream():
    jsonl = "\n".join(
        [
            json.dumps(
                {
                    "version": "1.0",
                    "createSurface": {"surfaceId": "s1", "catalogId": BASIC_CATALOG},
                }
            ),
            json.dumps(
                {
                    "version": "1.0",
                    "updateComponents": {
                        "surfaceId": "s1",
                        "components": [
                            {"id": "root", "component": "Card", "children": ["col"]},
                            {"id": "col", "component": "Column", "children": ["btn"]},
                            {"id": "btn", "component": "Button", "label": "Go"},
                        ],
                    },
                }
            ),
            json.dumps(
                {
                    "version": "1.0",
                    "updateDataModel": {"surfaceId": "s1", "path": "/", "value": {"ok": True}},
                }
            ),
            json.dumps(
                {
                    "version": "1.0",
                    "action": {"surfaceId": "s1", "name": "submit", "context": {}},
                }
            ),
            json.dumps(
                {
                    "version": "1.0",
                    "callAgentFunction": {
                        "functionCallId": "fc_1",
                        "surfaceId": "s1",
                        "name": "verify",
                        "arguments": {},
                    },
                }
            ),
            json.dumps({"version": "1.0", "deleteSurface": {"surfaceId": "s1"}}),
        ]
    )
    envelopes = validate_a2ui.parse_input(jsonl)
    errors, warnings = validate_a2ui.validate_envelopes(envelopes)
    assert errors == []
    assert warnings == []


def test_rejects_bad_version_and_multiple_payload_keys():
    errors, _ = validate_a2ui.validate_envelopes(
        [
            {
                "version": "0.8",
                "createSurface": {"surfaceId": "s1", "catalogId": BASIC_CATALOG},
                "deleteSurface": {"surfaceId": "s1"},
            }
        ]
    )
    assert any("version '1.0'" in e for e in errors)
    assert any("exactly one A2UI payload key" in e for e in errors)


def test_rejects_dangling_children_duplicates_bad_paths_and_html():
    errors, _ = validate_a2ui.validate_envelopes(
        [
            {
                "version": "1.0",
                "createSurface": {
                    "surfaceId": "s1",
                    "catalogId": BASIC_CATALOG,
                    "components": [
                        {"id": "root", "component": "Column", "children": ["missing_child"]},
                        {"id": "dup", "component": "Text", "text": {"@path": "no_leading_slash"}},
                        {"id": "dup", "component": "<script>"},
                    ],
                },
            }
        ]
    )
    joined = "\n".join(errors)
    assert "dangling child reference 'missing_child'" in joined
    assert "duplicate component id 'dup'" in joined
    assert "'@path' must be a JSON Pointer" in joined
    assert "HTML/script tag rejected" in joined


def test_warns_on_unknown_component_for_basic_catalog_without_failing():
    errors, warnings = validate_a2ui.validate_envelopes(
        [
            {
                "version": "1.0",
                "createSurface": {
                    "surfaceId": "s1",
                    "catalogId": BASIC_CATALOG,
                    "components": [{"id": "root", "component": "CustomChart"}],
                },
            }
        ]
    )
    assert errors == []
    assert len(warnings) == 1
    assert "CustomChart" in warnings[0]
