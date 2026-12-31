#!/usr/bin/env python3
"""stdio MCP server for the CubeSandbox Orca plugin."""

from __future__ import annotations

import json
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from cubesandbox import DEFAULT_COMMAND, CubeSandboxError, health, run_command  # noqa: E402

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "cubesandbox", "version": "0.1.1"}

TOOLS = [
    {
        "name": "cubesandbox_health",
        "description": "Check whether the local CubeSandbox CubeAPI is healthy.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "cubesandbox_run_command",
        "description": (
            "Create a sandbox from the ready template, run one command, return stdout, "
            "stderr, and exit code, then delete the sandbox even if the command fails."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "Shell command to run inside the sandbox. Defaults to uname -a.",
                },
                "timeout": {
                    "type": "number",
                    "description": "Command timeout in seconds. Defaults to 60.",
                },
            },
            "additionalProperties": False,
        },
    },
]

_FRAMING = None


def _read_content_length_body(first_line: bytes) -> dict | None:
    headers = {}
    line = first_line
    while True:
        if line in (b"\r\n", b"\n"):
            break
        decoded = line.decode("utf-8")
        if ":" not in decoded:
            return None
        key, value = decoded.split(":", 1)
        headers[key.strip().lower()] = value.strip()
        line = sys.stdin.buffer.readline()
        if not line:
            return None
    length = int(headers.get("content-length") or "0")
    if length <= 0:
        return None
    body = sys.stdin.buffer.read(length)
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def _read_message() -> dict | None:
    global _FRAMING
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            continue
        if _FRAMING is None:
            stripped = line.lstrip()
            _FRAMING = "ndjson" if stripped.startswith((b"{", b"[")) else "cl"
        if _FRAMING == "ndjson":
            return json.loads(line.decode("utf-8"))
        return _read_content_length_body(line)


def _write_message(message: dict) -> None:
    body = json.dumps(message, ensure_ascii=False).encode("utf-8")
    if _FRAMING == "cl":
        sys.stdout.buffer.write(b"Content-Length: %d\r\n\r\n" % len(body))
        sys.stdout.buffer.write(body)
    else:
        sys.stdout.buffer.write(body + b"\n")
    sys.stdout.buffer.flush()


def _result(req_id, result) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _tool_text(payload: dict, is_error: bool = False) -> dict:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
        "isError": is_error,
    }


def _call_tool(name: str, arguments: dict) -> dict:
    if name == "cubesandbox_health":
        return _tool_text(health())
    if name == "cubesandbox_run_command":
        command = arguments.get("command") or DEFAULT_COMMAND
        timeout = float(arguments.get("timeout") or 60)
        result = run_command(command, timeout=timeout)
        result["sandboxDeleted"] = True
        return _tool_text(result, is_error=result.get("exitCode") != 0)
    raise CubeSandboxError("unknown tool: %s" % name)


def _handle(message: dict) -> dict | None:
    method = message.get("method")
    req_id = message.get("id")
    if method == "initialize":
        return _result(
            req_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        )
    if method == "notifications/initialized" or method == "initialized":
        return None
    if method == "ping":
        return _result(req_id, {})
    if method == "tools/list":
        return _result(req_id, {"tools": TOOLS})
    if method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name")
        arguments = params.get("arguments") or {}
        try:
            return _result(req_id, _call_tool(name, arguments))
        except Exception as exc:
            return _result(req_id, _tool_text({"ok": False, "error": str(exc)}, is_error=True))
    if req_id is None:
        return None
    return _error(req_id, -32601, "method not found: %s" % method)


def main() -> int:
    while True:
        try:
            message = _read_message()
        except Exception:
            traceback.print_exc(file=sys.stderr)
            return 1
        if message is None:
            return 0
        try:
            reply = _handle(message)
        except Exception:
            traceback.print_exc(file=sys.stderr)
            req_id = message.get("id")
            reply = _error(req_id, -32603, "internal error") if req_id is not None else None
        if reply is not None:
            _write_message(reply)


if __name__ == "__main__":
    sys.exit(main())
