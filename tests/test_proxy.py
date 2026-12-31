from __future__ import annotations

import urllib.request

import cubesandbox


def _capture_openers(monkeypatch):
    seen = []
    real_build = urllib.request.build_opener

    def fake_build(*handlers):
        seen.append(handlers)
        return real_build(*handlers)

    monkeypatch.setattr(cubesandbox.urllib.request, "build_opener", fake_build)
    return seen


def test_local_urls_skip_the_http_proxy(monkeypatch):
    seen = _capture_openers(monkeypatch)
    for url in (
        "http://127.0.0.1:3000",
        "http://localhost:3000",
        "http://[::1]:3000",
    ):
        assert cubesandbox._is_local(url) is True
        cubesandbox._opener(url)
        handlers = seen[-1]
        assert len(handlers) == 1
        assert isinstance(handlers[0], urllib.request.ProxyHandler)
        assert handlers[0].proxies == {}


def test_remote_urls_keep_the_default_proxy_handler(monkeypatch):
    seen = _capture_openers(monkeypatch)
    url = "http://cube.example:3000"
    assert cubesandbox._is_local(url) is False
    cubesandbox._opener(url)
    assert seen[-1] == ()
