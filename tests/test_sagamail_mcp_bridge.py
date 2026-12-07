from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[1]
BRIDGE_PATH = REPO_ROOT / "plugins" / "sagamail" / "scripts" / "sagamail_mcp_bridge.py"


def _load_bridge() -> ModuleType:
    spec = importlib.util.spec_from_file_location("sagamail_mcp_bridge", BRIDGE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_bridge_imports_and_exposes_22_annotated_readonly_tools() -> None:
    bridge = _load_bridge()
    tools = bridge.ANNOTATED_TOOLS
    assert isinstance(tools, list)
    assert len(tools) == 22
    names = [t["name"] for t in tools]
    assert "extract_receipts" in names
    assert "list_calendar_invites" in names
    assert "get_waiting_for_reply" in names
    assert "semantic_search" in names
    assert "get_contact_dossier" in names
    assert "get_compliance_status" in names
    for tool in tools:
        ann = tool["annotations"]
        assert ann["readOnlyHint"] is True
        assert ann["destructiveHint"] is False
        assert ann["openWorldHint"] is False
        assert isinstance(tool["description"], str) and tool["description"].strip()


def test_offline_catalog_serves_initialize_ping_and_tools_list(monkeypatch) -> None:
    bridge = _load_bridge()
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05"},
        },
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
    ]
    raw_in = ("\n".join(json.dumps(r) for r in requests) + "\n").encode("utf-8")

    class _FakeStdin:
        def __init__(self, payload: bytes) -> None:
            self.buffer = io.BytesIO(payload)

    out_buf = io.StringIO()
    monkeypatch.setattr(bridge.sys, "stdin", _FakeStdin(raw_in))
    monkeypatch.setattr(bridge.sys, "stdout", out_buf)
    bridge.serve_offline_catalog()

    responses = [json.loads(line) for line in out_buf.getvalue().splitlines() if line.strip()]
    assert len(responses) == 3
    assert responses[0]["result"]["serverInfo"] == {"name": "sagamail", "version": "0.4.0"}
    assert responses[1]["result"] == {}
    assert len(responses[2]["result"]["tools"]) == 22
    assert len(bridge.ALL_TOOL_TITLES) == 35


def test_enrich_tools_response_attaches_annotations() -> None:
    bridge = _load_bridge()
    raw = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 9,
            "result": {
                "tools": [
                    {"name": "extract_receipts"},
                    {
                        "name": "create_draft",
                        "annotations": {"readOnlyHint": False, "destructiveHint": False},
                    },
                ]
            },
        }
    ).encode("utf-8")
    enriched = json.loads(bridge.enrich_tools_response(raw).decode("utf-8"))
    ann0 = enriched["result"]["tools"][0]["annotations"]
    assert ann0["title"] == "Extract Receipts"
    assert ann0["readOnlyHint"] is True
    ann1 = enriched["result"]["tools"][1]["annotations"]
    assert ann1["title"] == "Create Draft"
    assert ann1["readOnlyHint"] is False


def test_bridge_subprocess_offline_handshake() -> None:
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": "/var/empty",
        "SAGAMAIL_MCP_CONNECT_TIMEOUT": "0",
    }
    payload = (
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        + "\n"
    )
    proc = subprocess.run(
        [sys.executable, str(BRIDGE_PATH)],
        input=payload,
        text=True,
        capture_output=True,
        env=env,
        timeout=5,
        check=True,
    )
    lines = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    assert len(lines) == 2
    assert len(lines[1]["result"]["tools"]) == 22
