from __future__ import annotations

import server


def test_mcp_tools_list_names():
    reply = server._handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = [tool["name"] for tool in reply["result"]["tools"]]
    assert names == [
        "cubesandbox_health",
        "cubesandbox_list_templates",
        "cubesandbox_run_command",
    ]


def test_mcp_secret_arguments_are_rejected(monkeypatch):
    def fail_health(*args, **kwargs):
        raise AssertionError("health must not run when a secret argument is present")

    monkeypatch.setattr(server, "health", fail_health)
    reply = server._handle(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "cubesandbox_health",
                "arguments": {"apiKey": "nope"},
            },
        }
    )
    payload = reply["result"]
    assert payload["isError"] is True
    assert "secrets are not accepted" in payload["content"][0]["text"]


def test_mcp_secret_argument_helper_rejects_token_and_password():
    for key in ("apiKey", "accessToken", "clientSecret", "password"):
        try:
            server._reject_secret_args({key: "nope"})
        except server.CubeSandboxError as exc:
            assert "secrets are not accepted" in str(exc)
        else:
            raise AssertionError("expected secret argument %s to be rejected" % key)
