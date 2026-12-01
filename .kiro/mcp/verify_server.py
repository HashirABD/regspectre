#!/usr/bin/env python3
"""Zero-dependency stdio MCP server for RegSpectre deterministic RTL verification.

Wraps backend.validation, backend.rdl_import, and engine.sim_runner directly.
No LLM calls and no network I/O; all verification runs through cocotb + Icarus Verilog.
"""

import json
import os
import sys
from pathlib import Path

_VENV_BIN = str(Path(sys.executable).parent)
if _VENV_BIN not in os.environ.get('PATH', '').split(os.pathsep):
    os.environ['PATH'] = _VENV_BIN + os.pathsep + os.environ.get('PATH', '')

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Protect JSON-RPC stdout from any accidental prints inside imported modules.
_REAL_STDOUT = sys.stdout
sys.stdout = sys.stderr

from backend.rdl_import import active_regmap  # noqa: E402
from backend.validation import ErrorReply, validate_run_request  # noqa: E402
from engine.sim_runner import (  # noqa: E402
    SimulationBusy,
    SimulationFailed,
    SimulationTimeout,
    run_replays,
)
from engine.snippets import DEMO_SOURCES  # noqa: E402

SERVER_NAME = "regspectre-verify"
SERVER_VERSION = "1.0.0"
RUN_TIMEOUT_S = 60.0
SUPPORTED_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")

TOOLS = [
    {
        "name": "verify_c_snippet",
        "description": (
            "Deterministically replay a C firmware snippet (custom c_source or built-in "
            "demo snippet name) against rtl/uart_ctrl.sv using cocotb and Icarus Verilog. "
            "Returns the exact hardware bug report and replayed register state."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "c_source": {
                    "type": "string",
                    "description": "Custom C firmware snippet to verify against RTL.",
                },
                "snippet": {
                    "type": "string",
                    "description": "Built-in demo snippet name (use list_demo_snippets to inspect).",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "list_demo_snippets",
        "description": "List all built-in RegSpectre demo C firmware snippets and their source code.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "get_register_map",
        "description": "Return the active hardware register map schema (offsets, bitfields, access modes).",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
]


def _send(payload: dict) -> None:
    _REAL_STDOUT.write(json.dumps(payload, separators=(",", ":")) + "\n")
    _REAL_STDOUT.flush()


def _reply(req_id, result: dict) -> None:
    _send({"jsonrpc": "2.0", "id": req_id, "result": result})


def _error(req_id, code: int, message: str) -> None:
    _send({"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}})


def _tool_result(data: dict | list, is_error: bool = False) -> dict:
    return {
        "content": [{"type": "text", "text": json.dumps(data, indent=2)}],
        "isError": is_error,
    }


def _call_verify(arguments: dict) -> dict:
    payload = {}
    if arguments.get("c_source") is not None:
        payload["c_source"] = arguments["c_source"]
    if arguments.get("snippet") is not None:
        payload["snippet"] = arguments["snippet"]

    checked = validate_run_request(json.dumps(payload).encode("utf-8"))
    if isinstance(checked, ErrorReply):
        return _tool_result(checked.body, is_error=True)

    try:
        records = run_replays(checked.as_run(), RUN_TIMEOUT_S)
    except SimulationBusy:
        return _tool_result({"error": "busy"}, is_error=True)
    except SimulationTimeout:
        return _tool_result({"error": "timeout"}, is_error=True)
    except SimulationFailed as exc:
        msg = exc.message.replace("\r", " ").replace("\n", " ").strip()[:300]
        return _tool_result({"error": "simulation_failed", "message": msg}, is_error=True)
    except Exception as exc:
        return _tool_result({"error": "unexpected", "message": str(exc)[:300]}, is_error=True)

    record = records[0]
    return _tool_result(
        {"report": record["report"], "replayed_state": record["replayed_state"]},
        is_error=False,
    )


def _handle_request(msg: dict) -> None:
    req_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}

    if req_id is None:
        return

    if method == "initialize":
        req_ver = params.get("protocolVersion")
        version = req_ver if req_ver in SUPPORTED_VERSIONS else SUPPORTED_VERSIONS[0]
        _reply(
            req_id,
            {
                "protocolVersion": version,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        )
        return

    if method == "ping":
        _reply(req_id, {})
        return

    if method == "tools/list":
        _reply(req_id, {"tools": TOOLS})
        return

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            _error(req_id, -32602, "Tool arguments must be an object")
            return
        if name == "list_demo_snippets":
            data = [{"name": n, "source": s} for n, s in DEMO_SOURCES]
            _reply(req_id, _tool_result(data))
            return
        if name == "get_register_map":
            _reply(req_id, _tool_result(active_regmap()))
            return
        if name == "verify_c_snippet":
            _reply(req_id, _call_verify(arguments))
            return
        _error(req_id, -32602, f"Unknown tool: {name}")
        return

    _error(req_id, -32601, f"Method not found: {method}")


def main() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            _error(None, -32700, "Parse error")
            continue
        if not isinstance(msg, dict):
            _error(None, -32600, "Invalid Request")
            continue
        _handle_request(msg)


if __name__ == "__main__":
    main()
