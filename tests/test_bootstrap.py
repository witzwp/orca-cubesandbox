from __future__ import annotations

import json
import os

import bootstrap
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST_PATH = os.path.join(ROOT, "orca-plugin.json")


def _write_install(root, folder, plugin_id, hashname="contenthash"):
    plugin_dir = os.path.join(root, folder)
    content = os.path.join(plugin_dir, hashname)
    mcp_dir = os.path.join(content, "mcp")
    os.makedirs(mcp_dir)
    with open(os.path.join(plugin_dir, "current"), "w", encoding="utf-8") as handle:
        handle.write(hashname + "\n")
    with open(os.path.join(content, "orca-plugin.json"), "w", encoding="utf-8") as handle:
        json.dump({"id": plugin_id, "manifestVersion": 2}, handle)
    launch = os.path.join(mcp_dir, "launch.py")
    with open(launch, "w", encoding="utf-8") as handle:
        handle.write("# launcher placeholder\n")
    return os.path.realpath(launch)


def test_manifest_start_args_are_readable_single_line():
    with open(MANIFEST_PATH, encoding="utf-8") as handle:
        manifest = json.load(handle)
    args = manifest["contributes"]["mcpServers"][0]["args"]
    assert args[0] == "-c"
    command = args[1]
    assert "\n" not in command
    assert "exec(" not in command
    compile(command, "orca-plugin.json", "exec")


def test_bootstrap_finder_one_match(tmp_path):
    root = str(tmp_path / "plugins")
    os.makedirs(root)
    expected = _write_install(root, "local.cubesandbox", "cubesandbox")
    _write_install(root, "other.plugin", "other-plugin")

    matches = bootstrap.find_launches([root])
    assert matches == [expected]
    assert bootstrap.resolve_launch([root]) == expected


def test_bootstrap_finder_no_match(tmp_path):
    root = str(tmp_path / "plugins")
    os.makedirs(root)
    _write_install(root, "other.plugin", "other-plugin")

    assert bootstrap.find_launches([root]) == []
    with pytest.raises(SystemExit) as exc:
        bootstrap.resolve_launch([root])
    assert exc.value.code == 2


def test_bootstrap_finder_multiple_matches(tmp_path):
    root = str(tmp_path / "plugins")
    os.makedirs(root)
    first = _write_install(root, "local.cubesandbox", "cubesandbox", "hash-one")
    second = _write_install(root, "copy.cubesandbox", "cubesandbox", "hash-two")

    matches = bootstrap.find_launches([root])
    assert sorted(matches) == sorted([first, second])
    with pytest.raises(SystemExit) as exc:
        bootstrap.resolve_launch([root])
    assert exc.value.code == 2
