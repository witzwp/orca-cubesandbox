from __future__ import annotations

import json

import cubesandbox
import pytest


class FakeCluster(object):
    def __init__(self, command_status=200, command_body=b""):
        self.command_status = command_status
        self.command_body = command_body
        self.deleted = False
        self.calls = []

    def request(self, url, method="GET", data=None, headers=None, timeout=60):
        self.calls.append((method, url))
        if url.endswith("/templates"):
            body = [{"templateID": "tpl-ready", "status": "READY"}]
            return 200, {}, json.dumps(body).encode("utf-8")
        if url.endswith("/sandboxes") and method == "POST":
            body = {
                "sandboxID": "sbx-1",
                "templateID": "tpl-ready",
                "envdAccessToken": "tok",
            }
            return 201, {}, json.dumps(body).encode("utf-8")
        if url.endswith("/sandboxes/sbx-1") and method == "GET":
            if self.deleted:
                return 404, {}, b""
            return 200, {}, json.dumps({"sandboxID": "sbx-1", "state": "running"}).encode("utf-8")
        if url.endswith("/sandboxes/sbx-1") and method == "DELETE":
            self.deleted = True
            return 204, {}, b""
        if url.endswith("/health"):
            return 200, {}, b"{}"
        if url.endswith("/process.Process/Start"):
            return self.command_status, {}, self.command_body
        raise AssertionError("unexpected request %s %s" % (method, url))


def _config():
    return cubesandbox.ClusterConfig(
        api_url="http://cube.test:3000",
        proxy_url="http://cube.test",
        template_id=None,
        api_key="",
    )


def test_sandbox_is_deleted_when_command_start_fails(monkeypatch):
    cluster = FakeCluster(command_status=500, command_body=b"boom")
    monkeypatch.setattr(cubesandbox, "_request", cluster.request)
    with pytest.raises(cubesandbox.CubeSandboxError, match="command start failed"):
        cubesandbox.run_command("false", config=_config())
    assert cluster.deleted is True
    assert ("DELETE", "http://cube.test:3000/sandboxes/sbx-1") in cluster.calls


def test_sandbox_is_deleted_when_command_returns_nonzero(monkeypatch):
    end = {
        "event": {
            "end": {
                "exitCode": 7,
                "exited": True,
            }
        }
    }
    payload = json.dumps(end).encode("utf-8")
    frame = b"\x00" + len(payload).to_bytes(4, "big") + payload
    cluster = FakeCluster(command_status=200, command_body=frame)
    monkeypatch.setattr(cubesandbox, "_request", cluster.request)
    result = cubesandbox.run_command("false", config=_config())
    assert result["exitCode"] == 7
    assert result["ok"] is False
    assert cluster.deleted is True
    assert ("DELETE", "http://cube.test:3000/sandboxes/sbx-1") in cluster.calls
