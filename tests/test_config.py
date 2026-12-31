from __future__ import annotations

import cubesandbox


def test_cluster_config_defaults():
    config = cubesandbox.resolve_config()
    assert config.api_url == "http://127.0.0.1:3000"
    assert config.proxy_url == "http://127.0.0.1"
    assert config.template_id is None
    assert config.api_key == ""


def test_env_precedence_prefers_e2b_api_url(monkeypatch):
    monkeypatch.setenv("CUBE_API_URL", "http://cube.example:3000")
    monkeypatch.setenv("E2B_API_URL", "http://e2b.example:3000/")
    config = cubesandbox.resolve_config()
    assert config.api_url == "http://e2b.example:3000"
    assert config.proxy_url == "http://e2b.example"


def test_env_precedence_falls_back_to_cube_api_url(monkeypatch):
    monkeypatch.setenv("CUBE_API_URL", "https://cube.example:3443")
    config = cubesandbox.resolve_config()
    assert config.api_url == "https://cube.example:3443"
    assert config.proxy_url == "https://cube.example"


def test_explicit_arguments_override_environment(monkeypatch):
    monkeypatch.setenv("E2B_API_URL", "http://env.example:3000")
    monkeypatch.setenv("E2B_SANDBOX_URL", "http://env-proxy.example")
    monkeypatch.setenv("CUBE_TEMPLATE_ID", "tpl-env")
    config = cubesandbox.resolve_config(
        api_url="http://arg.example:3000",
        proxy_url="http://arg-proxy.example",
        template_id="tpl-arg",
    )
    assert config.api_url == "http://arg.example:3000"
    assert config.proxy_url == "http://arg-proxy.example"
    assert config.template_id == "tpl-arg"


def test_proxy_and_template_env_precedence(monkeypatch):
    monkeypatch.setenv("CUBE_PROXY_URL", "http://cube-proxy.example")
    monkeypatch.setenv("E2B_SANDBOX_URL", "http://e2b-proxy.example/")
    monkeypatch.setenv("E2B_TEMPLATE_ID", "tpl-e2b")
    monkeypatch.setenv("CUBE_TEMPLATE_ID", "tpl-cube")
    monkeypatch.setenv("CUBE_API_KEY", "cube-key-value")
    monkeypatch.setenv("E2B_API_KEY", "e2b-key-value")
    config = cubesandbox.resolve_config()
    assert config.proxy_url == "http://e2b-proxy.example"
    assert config.template_id == "tpl-cube"
    assert config.api_key == "e2b-key-value"


def test_proxy_url_derivation_from_http_and_https():
    assert cubesandbox.derive_proxy_url("http://127.0.0.1:3000") == "http://127.0.0.1"
    assert cubesandbox.derive_proxy_url("https://cube.example:3443") == "https://cube.example"
    assert cubesandbox.derive_proxy_url("http://[::1]:3000") == "http://[::1]"


def test_proxy_url_derivation_requires_host():
    try:
        cubesandbox.derive_proxy_url("not-a-url")
    except cubesandbox.CubeSandboxError as exc:
        assert "cannot derive CubeProxy URL" in str(exc)
    else:
        raise AssertionError("expected CubeSandboxError")
