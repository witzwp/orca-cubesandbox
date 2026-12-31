#!/usr/bin/env python3
"""Run the sample CubeSandbox business without installing the Orca plugin."""

from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from cubesandbox import DEFAULT_COMMAND, CubeSandboxError, health, list_sandboxes, run_command  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Check CubeSandbox health and run one command in a sandbox.")
    parser.add_argument("command", nargs="?", default=DEFAULT_COMMAND, help="command to run (default: uname -a)")
    parser.add_argument("--timeout", type=float, default=60, help="command timeout in seconds")
    args = parser.parse_args()

    try:
        health_body = health()
        result = run_command(args.command, timeout=args.timeout)
        remaining = [
            item.get("sandboxID")
            for item in list_sandboxes()
            if item.get("sandboxID") == result.get("sandboxId")
        ]
        payload = {
            "health": health_body,
            "command": result.get("command"),
            "stdout": result.get("stdout"),
            "stderr": result.get("stderr"),
            "exitCode": result.get("exitCode"),
            "sandboxId": result.get("sandboxId"),
            "sandboxDeleted": not remaining,
            "ok": bool(result.get("ok")) and health_body.get("status") == "ok" and not remaining,
        }
        json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return 0 if payload["ok"] else 1
    except CubeSandboxError as exc:
        json.dump({"ok": False, "error": str(exc)}, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
