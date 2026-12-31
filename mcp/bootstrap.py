#!/usr/bin/env python3
"""Find the installed CubeSandbox plugin and start its MCP launcher.

Orca stores MCP args as written and does not rewrite a relative script path
to the plugin directory. The manifest therefore starts this file with a
one-line python3 -c locator that selects plugin directories whose names end
with .cubesandbox, reads only that directory's current content hash, and runs
the current install's mcp/bootstrap.py. This module owns JSON id and
uniqueness checks: it skips unreadable or incomplete neighbor plugins and
leftover content hashes, reads each current orca-plugin.json id, selects the
unique cubesandbox install, and runs that install's mcp/launch.py. The search
does not depend on the agent working directory.
"""

from __future__ import annotations

import json
import os
import runpy
import sys
from typing import Iterable, List, Optional, Sequence

PLUGIN_ID = "cubesandbox"
LAUNCH_RELATIVE = os.path.join("mcp", "launch.py")


def plugin_roots(
    environ: Optional[dict] = None,
    platform: Optional[str] = None,
    home: Optional[str] = None,
) -> List[str]:
    """Return Orca plugin directories for this process."""
    env = os.environ if environ is None else environ
    plat = sys.platform if platform is None else platform
    user_home = os.path.expanduser("~") if home is None else home
    roots: List[str] = []

    override = (env.get("ORCA_USER_DATA_PATH") or "").strip()
    if override:
        roots.append(os.path.join(override, "plugins"))

    if plat == "darwin":
        roots.append(
            os.path.join(user_home, "Library", "Application Support", "orca", "plugins")
        )
    elif plat == "win32":
        appdata = (env.get("APPDATA") or "").strip()
        if appdata:
            roots.append(os.path.join(appdata, "orca", "plugins"))
    else:
        xdg = (env.get("XDG_CONFIG_HOME") or "").strip() or os.path.join(
            user_home, ".config"
        )
        roots.append(os.path.join(xdg, "orca", "plugins"))
    return roots


def _root_key(root: str) -> str:
    try:
        return os.path.normcase(os.path.realpath(root))
    except OSError:
        return os.path.normcase(root)


def _safe_hashname(hashname: str) -> bool:
    if not hashname:
        return False
    if os.path.sep in hashname:
        return False
    if os.path.altsep and os.path.altsep in hashname:
        return False
    return hashname not in (".", "..")


def _read_manifest_id(manifest: str) -> Optional[str]:
    try:
        with open(manifest, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    if isinstance(data, dict):
        plugin_id = data.get("id")
        if isinstance(plugin_id, str):
            return plugin_id
    return None


def find_launches(roots: Optional[Sequence[str]] = None) -> List[str]:
    """Return unique mcp/launch.py paths for installed cubesandbox plugins."""
    matches: List[str] = []
    checked = set()
    search_roots: Iterable[str] = plugin_roots() if roots is None else roots

    for root in search_roots:
        if not root or not os.path.isdir(root):
            continue
        root_key = _root_key(root)
        if root_key in checked:
            continue
        checked.add(root_key)
        try:
            names = os.listdir(root)
        except OSError:
            continue
        for name in names:
            plugin_dir = os.path.join(root, name)
            current = os.path.join(plugin_dir, "current")
            if not os.path.isdir(plugin_dir) or not os.path.isfile(current):
                continue
            try:
                with open(current, encoding="utf-8") as handle:
                    hashname = handle.read().strip()
            except OSError:
                continue
            if not _safe_hashname(hashname):
                continue
            content = os.path.join(plugin_dir, hashname)
            manifest = os.path.join(content, "orca-plugin.json")
            launch = os.path.join(content, LAUNCH_RELATIVE)
            if (
                not os.path.isdir(content)
                or not os.path.isfile(manifest)
                or not os.path.isfile(launch)
            ):
                continue
            if _read_manifest_id(manifest) != PLUGIN_ID:
                continue
            try:
                launch_real = os.path.realpath(launch)
            except OSError:
                launch_real = launch
            if launch_real not in matches:
                matches.append(launch_real)
    return matches


def resolve_launch(roots: Optional[Sequence[str]] = None) -> str:
    """Return the single installed launcher, or exit if the match is not unique."""
    matches = find_launches(roots)
    if not matches:
        sys.stderr.write(
            "cubesandbox MCP launcher not found in Orca plugin directories\n"
        )
        raise SystemExit(2)
    if len(matches) > 1:
        sys.stderr.write(
            "multiple cubesandbox plugin installs found; keep one install "
            "whose orca-plugin.json id is cubesandbox\n"
        )
        raise SystemExit(2)
    return matches[0]


def main() -> int:
    script = resolve_launch()
    sys.argv[0] = script
    runpy.run_path(script, run_name="__main__")
    return 0


if __name__ == "__main__":
    sys.exit(main())
