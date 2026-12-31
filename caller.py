#!/usr/bin/env python3
"""Run the sample CubeSandbox business without installing the Orca plugin."""

from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from cubesandbox import (  # noqa: E402
    DEFAULT_COMMAND,
    CubeSandboxError,
    health,
    list_sandboxes,
    list_templates,
    resolve_config,
    run_command,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Check CubeSandbox health and run one command in a sandbox.")
    parser.add_argument("command", nargs="?", default=DEFAULT_COMMAND, help="command to run (default: uname -a)")
    parser.add_argument("--timeout", type=float, default=60, help="command timeout in seconds")
    parser.add_argument("--api-url", help="CubeAPI URL for this run")
    parser.add_argument("--proxy-url", help="CubeProxy URL for this run")
    parser.add_argument("--template-id", help="template ID for this run")
    parser.add_argument("--list-templates", action="store_true", help="list templates and exit")
    args = parser.parse_args()

    try:
        config = resolve_config(
            api_url=args.api_url,
            proxy_url=args.proxy_url,
            template_id=args.template_id,
        )
        if args.list_templates:
            payload = {
                "apiUrl": config.api_url,
                "templates": list_templates(config),
                "ok": True,
            }
            json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
            sys.stdout.write("\n")
            return 0
        health_body = health(config)
        result = run_command(args.command, timeout=args.timeout, config=config)
        remaining = [
            item.get("sandboxID")
            for item in list_sandboxes(config)
            if item.get("sandboxID") == result.get("sandboxId")
        ]
        payload = {
            "health": health_body,
            "apiUrl": config.api_url,
            "proxyUrl": config.proxy_url,
            "command": result.get("command"),
            "stdout": result.get("stdout"),
            "stderr": result.get("stderr"),
            "exitCode": result.get("exitCode"),
            "sandboxId": result.get("sandboxId"),
            "templateId": result.get("templateId"),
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
