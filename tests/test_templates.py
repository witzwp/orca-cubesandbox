from __future__ import annotations

import json

import cubesandbox
import pytest


def _config():
    return cubesandbox.ClusterConfig(
        api_url="http://cube.test:3000",
        proxy_url="http://cube.test",
        template_id=None,
        api_key="",
    )


def _mock_templates(monkeypatch, templates):
    def fake_request(url, method="GET", data=None, headers=None, timeout=60):
        assert url == "http://cube.test:3000/templates"
        assert method == "GET"
        return 200, {"content-type": "application/json"}, json.dumps(templates).encode("utf-8")

    monkeypatch.setattr(cubesandbox, "_request", fake_request)


def test_template_discovery_uses_the_single_ready_template(monkeypatch):
    _mock_templates(
        monkeypatch,
        [
            {"templateID": "tpl-ready", "status": "READY"},
            {"templateID": "tpl-building", "status": "BUILDING"},
        ],
    )
    assert cubesandbox.resolve_template_id(_config()) == "tpl-ready"


def test_template_discovery_fails_when_none_are_ready(monkeypatch):
    _mock_templates(
        monkeypatch,
        [{"templateID": "tpl-building", "status": "BUILDING"}],
    )
    with pytest.raises(cubesandbox.CubeSandboxError, match="no READY template found"):
        cubesandbox.resolve_template_id(_config())


def test_template_discovery_fails_when_more_than_one_is_ready(monkeypatch):
    _mock_templates(
        monkeypatch,
        [
            {"templateID": "tpl-one", "status": "READY"},
            {"templateId": "tpl-two", "status": "ready"},
        ],
    )
    with pytest.raises(cubesandbox.CubeSandboxError, match="multiple READY templates found"):
        cubesandbox.resolve_template_id(_config())


def test_configured_template_id_skips_discovery(monkeypatch):
    def fail_request(*args, **kwargs):
        raise AssertionError("template discovery should not call HTTP")

    monkeypatch.setattr(cubesandbox, "_request", fail_request)
    config = _config()
    config.template_id = "tpl-fixed"
    assert cubesandbox.resolve_template_id(config) == "tpl-fixed"
