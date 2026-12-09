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


def test_bridge_imports_and_exposes_27_annotated_readonly_tools() -> None:
    bridge = _load_bridge()
    tools = bridge.ANNOTATED_TOOLS
    assert isinstance(tools, list)
    assert len(tools) == 27
    names = [t["name"] for t in tools]
    assert "extract_receipts" in names
    assert "list_calendar_invites" in names
    assert "get_waiting_for_reply" in names
    assert "semantic_search" in names
    assert "get_contact_dossier" in names
    assert "get_compliance_status" in names
    assert "preview_outbound_draft" in names
    assert "summarize_thread_memory" in names
    assert "prepare_chartvault_intake" in names
    assert "extract_finance_ledger_batch" in names
    assert "get_executive_escalation_digest" in names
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
    assert responses[0]["result"]["serverInfo"] == {"name": "sagamail", "version": "0.6.0"}
    assert "resources" in responses[0]["result"]["capabilities"]
    assert "prompts" in responses[0]["result"]["capabilities"]
    assert responses[1]["result"] == {}
    assert len(responses[2]["result"]["tools"]) == 27
    assert len(bridge.ALL_TOOL_TITLES) == 40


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
    assert len(lines[1]["result"]["tools"]) == 27


def test_unknown_method_uses_named_jsonrpc_constant(monkeypatch) -> None:
    bridge = _load_bridge()
    assert bridge.JSONRPC_METHOD_NOT_FOUND == -32601
    session = bridge.LiveAgentSession(connect_timeout_s=0.0)
    session.conn = None
    monkeypatch.setattr(bridge, "read_token", lambda: None)
    raw = session.handle_message({"jsonrpc": "2.0", "id": 77, "method": "nonexistent/method"})
    assert raw is not None
    parsed = json.loads(raw.decode("utf-8"))
    assert parsed["error"]["code"] == bridge.JSONRPC_METHOD_NOT_FOUND


def test_live_session_auto_reconnects_across_agent_restart(monkeypatch) -> None:
    import socket
    import threading

    bridge = _load_bridge()
    port_box: list[int] = [0]
    token_box: list[str] = ["tok-1"]

    def start_mock_agent(expected_token: str, gen: int) -> tuple[socket.socket, threading.Thread]:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", 0))
        srv.listen(2)
        port_box[0] = int(srv.getsockname()[1])

        def run() -> None:
            try:
                conn, _ = srv.accept()
            except OSError:
                return
            with conn:
                buf = b""
                authed = False
                while True:
                    data = conn.recv(4096)
                    if not data:
                        break
                    buf += data
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        if not line.strip():
                            continue
                        req = json.loads(line.decode("utf-8"))
                        rid = req.get("id")
                        method = req.get("method")
                        if method == "initialize":
                            assert req["params"]["_auth"] == expected_token
                            authed = True
                            resp: dict[str, object] = {
                                "jsonrpc": "2.0",
                                "id": rid,
                                "result": {"gen": gen},
                            }
                        else:
                            assert authed
                            resp = {
                                "jsonrpc": "2.0",
                                "id": rid,
                                "result": {"content": [{"type": "text", "text": f"gen-{gen}"}]},
                            }
                        conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                        if method == "tools/call" and gen == 1:
                            # Simulate SagaMailAgent restarting right after serving gen-1!
                            return

        th = threading.Thread(target=run, daemon=True)
        th.start()
        return srv, th

    monkeypatch.setattr(bridge, "read_port", lambda: port_box[0])
    monkeypatch.setattr(bridge, "read_token", lambda: token_box[0])

    srv1, th1 = start_mock_agent("tok-1", 1)
    session = bridge.LiveAgentSession(connect_timeout_s=1.0)
    try:
        r_init = session.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        assert r_init is not None and json.loads(r_init)["result"]["gen"] == 1

        r_call1 = session.handle_message(
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "ping"}}
        )
        assert r_call1 is not None
        assert json.loads(r_call1)["result"]["content"][0]["text"] == "gen-1"
        th1.join(timeout=2)
        srv1.close()

        # Agent restarts on a brand-new port + rotated mirror token:
        token_box[0] = "tok-2"
        srv2, th2 = start_mock_agent("tok-2", 2)
        try:
            r_call2 = session.handle_message(
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "ping"}}
            )
            assert r_call2 is not None
            assert json.loads(r_call2)["result"]["content"][0]["text"] == "gen-2"
        finally:
            session.close()
            srv2.close()
            th2.join(timeout=2)
    finally:
        session.close()


def test_v05_resources_and_prompts_offline_and_live_fallback(monkeypatch) -> None:
    import socket
    import threading

    bridge = _load_bridge()
    assert len(bridge.MCP_RESOURCES) == 2
    assert len(bridge.MCP_RESOURCE_TEMPLATES) == 3
    assert len(bridge.MCP_PROMPTS) == 6

    # 1. Offline prompts/get + resources/list + resources/templates/list
    session_off = bridge.LiveAgentSession(connect_timeout_s=0.0)
    monkeypatch.setattr(bridge, "read_token", lambda: None)
    r_res = json.loads(
        session_off.handle_message({"jsonrpc": "2.0", "id": 10, "method": "resources/list"})
    )
    assert [x["uri"] for x in r_res["result"]["resources"]] == [
        "sagamail://briefing/today",
        "sagamail://compliance/status",
    ]
    r_tpl = json.loads(
        session_off.handle_message(
            {"jsonrpc": "2.0", "id": 11, "method": "resources/templates/list"}
        )
    )
    assert [x["uriTemplate"] for x in r_tpl["result"]["resourceTemplates"]] == [
        "sagamail://thread/{threadID}",
        "sagamail://memory/thread/{threadID}",
        "sagamail://dossier/{email}",
    ]
    assert bridge.resolve_resource_tool_mapping("sagamail://memory/thread/th-42") == (
        "summarize_thread_memory",
        {"threadID": "th-42"},
    )
    r_prm = json.loads(
        session_off.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 12,
                "method": "prompts/get",
                "params": {"name": "clinic-phi-audit", "arguments": {"account": "clinic-1"}},
            }
        )
    )
    assert "clinic-1" in r_prm["result"]["messages"][0]["content"]["text"]
    for cross_prompt in (
        "chartvault-referral-intake",
        "corpbooks-financeflow-receipts",
        "moonitor-executive-brief",
    ):
        r_cp = json.loads(
            session_off.handle_message(
                {
                    "jsonrpc": "2.0",
                    "id": 13,
                    "method": "prompts/get",
                    "params": {"name": cross_prompt, "arguments": {"account": "acc-42"}},
                }
            )
        )
        assert "acc-42" in r_cp["result"]["messages"][0]["content"]["text"]

    # 2. Live 1.0.x compatibility fallback: daemon returns -32601 on resources/read,
    #    bridge transparently translates sagamail://dossier/dr@epione.ca -> get_contact_dossier!
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(2)
    port = int(srv.getsockname()[1])

    def run_legacy_daemon() -> None:
        conn, _ = srv.accept()
        with conn:
            buf = b""
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    raw_line, buf = buf.split(b"\n", 1)
                    if not raw_line.strip():
                        continue
                    req = json.loads(raw_line.decode("utf-8"))
                    m = req.get("method")
                    rid = req.get("id")
                    if m == "initialize":
                        resp: dict[str, object] = {
                            "jsonrpc": "2.0",
                            "id": rid,
                            "result": {"capabilities": {"tools": {"listChanged": False}}},
                        }
                    elif m == "tools/call":
                        assert req["params"]["name"] == "get_contact_dossier"
                        assert req["params"]["arguments"] == {"email": "dr@epione.ca"}
                        resp = {
                            "jsonrpc": "2.0",
                            "id": rid,
                            "result": {
                                "content": [{"type": "text", "text": json.dumps({"vipScore": 94})}]
                            },
                        }
                    else:
                        resp = {
                            "jsonrpc": "2.0",
                            "id": rid,
                            "error": {"code": -32601, "message": "Method not found"},
                        }
                    conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))

    th = threading.Thread(target=run_legacy_daemon, daemon=True)
    th.start()
    monkeypatch.setattr(bridge, "read_port", lambda: port)
    monkeypatch.setattr(bridge, "read_token", lambda: "tok-v05")
    session_live = bridge.LiveAgentSession(connect_timeout_s=1.0)
    try:
        init_raw = session_live.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        assert init_raw is not None
        init_obj = json.loads(init_raw)
        assert "resources" in init_obj["result"]["capabilities"]
        assert "prompts" in init_obj["result"]["capabilities"]

        read_raw = session_live.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "resources/read",
                "params": {"uri": "sagamail://dossier/dr@epione.ca"},
            }
        )
        assert read_raw is not None
        read_obj = json.loads(read_raw)
        contents = read_obj["result"]["contents"]
        assert contents[0]["uri"] == "sagamail://dossier/dr@epione.ca"
        assert json.loads(contents[0]["text"])["vipScore"] == 94
    finally:
        session_live.close()
        srv.close()
        th.join(timeout=2)
