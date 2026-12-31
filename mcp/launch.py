#!/usr/bin/env python3
"""Start the CubeSandbox MCP server from this plugin folder."""

from __future__ import annotations

import os
import runpy
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "mcp", "server.py")
sys.argv[0] = SCRIPT
runpy.run_path(SCRIPT, run_name="__main__")
