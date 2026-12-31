from __future__ import annotations

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "lib")
MCP = os.path.join(ROOT, "mcp")

for path in (LIB, MCP, ROOT):
    if path not in sys.path:
        sys.path.insert(0, path)

CLUSTER_ENV = (
    "E2B_API_URL",
    "CUBE_API_URL",
    "E2B_SANDBOX_URL",
    "CUBE_PROXY_URL",
    "CUBE_TEMPLATE_ID",
    "E2B_TEMPLATE_ID",
    "E2B_API_KEY",
    "CUBE_API_KEY",
)


@pytest.fixture(autouse=True)
def isolate_cluster_env(monkeypatch):
    for name in CLUSTER_ENV:
        monkeypatch.delenv(name, raising=False)
