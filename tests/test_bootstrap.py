from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

import bootstrap
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST_PATH = os.path.join(ROOT, "orca-plugin.json")
BOOTSTRAP_PATH = os.path.join(ROOT, "mcp", "bootstrap.py")


def _write_install(root, folder, plugin_id, hashname="contenthash", pretty=False):
    plugin_dir = os.path.join(root, folder)
    content = os.path.join(plugin_dir, hashname)
    mcp_dir = os.path.join(content, "mcp")
    os.makedirs(mcp_dir)
    with open(os.path.join(plugin_dir, "current"), "w", encoding="utf-8") as handle:
        handle.write(hashname + "\n")
    manifest = {"manifestVersion": 2, "name": folder, "id": plugin_id}
    with open(os.path.join(content, "orca-plugin.json"), "w", encoding="utf-8") as handle:
        if pretty:
            json.dump(manifest, handle, indent=2)
            handle.write("\n")
        else:
            json.dump(manifest, handle)
    launch = os.path.join(mcp_dir, "launch.py")
    with open(launch, "w", encoding="utf-8") as handle:
        handle.write("# launcher placeholder\n")
    return os.path.realpath(launch)


def _manifest_start_command():
    with open(MANIFEST_PATH, encoding="utf-8") as handle:
        manifest = json.load(handle)
    return manifest["contributes"]["mcpServers"][0]["args"]


def test_manifest_start_args_are_short_single_line_locator():
    with open(MANIFEST_PATH, encoding="utf-8") as handle:
        raw = handle.read()
    args = _manifest_start_command()
    assert args[0] == "-c"
    command = args[1]
    assert "\n" not in command
    assert "exec(" not in command
    assert "lambda" not in command
    assert "subprocess" not in command
    assert "__import__" not in command
    compile(command, "orca-plugin.json", "exec")
    command_lines = [
        line
        for line in raw.splitlines()
        if "bootstrap_candidates" in line and "runpy.run_path" in line
    ]
    assert len(command_lines) == 1
    assert "\n" not in command_lines[0]


def test_manifest_start_uses_current_cubesandbox_install(tmp_path):
    user_data = tmp_path / "userdata"
    plugins = user_data / "plugins"
    plugins.mkdir(parents=True)

    broken_dir = plugins / "broken.plugin"
    broken_content = broken_dir / "hash-broken"
    broken_content.mkdir(parents=True)
    (broken_dir / "current").write_text("hash-broken\n", encoding="utf-8")
    (broken_content / "orca-plugin.json").write_text("{not-json", encoding="utf-8")

    neighbor_dir = plugins / "other.plugin"
    neighbor_content = neighbor_dir / "hash-other"
    (neighbor_content / "mcp").mkdir(parents=True)
    (neighbor_dir / "current").write_text("hash-other\n", encoding="utf-8")
    (neighbor_content / "orca-plugin.json").write_text(
        '{\n  "name": "Other",\n  "id": "other-plugin"\n}\n',
        encoding="utf-8",
    )
    (neighbor_content / "mcp" / "bootstrap.py").write_text(
        "raise SystemExit('neighbor bootstrap must not run')\n",
        encoding="utf-8",
    )

    unread_dir = plugins / "stale.cubesandbox"
    unread_content = unread_dir / "hash-stale"
    (unread_content / "mcp").mkdir(parents=True)
    unread_current = unread_dir / "current"
    unread_current.write_text("hash-stale\n", encoding="utf-8")
    (unread_content / "mcp" / "bootstrap.py").write_text(
        "raise SystemExit('unreadable current must not run')\n",
        encoding="utf-8",
    )

    valid_dir = plugins / "local.cubesandbox"
    leftover_content = valid_dir / "hash-old"
    (leftover_content / "mcp").mkdir(parents=True)
    (leftover_content / "orca-plugin.json").write_text(
        '{\n  "id": "cubesandbox"\n}\n',
        encoding="utf-8",
    )
    (leftover_content / "mcp" / "bootstrap.py").write_text(
        "raise SystemExit('leftover bootstrap must not run')\n",
        encoding="utf-8",
    )
    (leftover_content / "mcp" / "launch.py").write_text(
        "raise SystemExit('leftover launch must not run')\n",
        encoding="utf-8",
    )

    valid_content = valid_dir / "hash-valid"
    (valid_content / "mcp").mkdir(parents=True)
    (valid_dir / "current").write_text("hash-valid\n", encoding="utf-8")
    (valid_content / "orca-plugin.json").write_text(
        '{\n  "manifestVersion": 2,\n  "name": "CubeSandbox",\n  "id": "cubesandbox"\n}\n',
        encoding="utf-8",
    )
    shutil.copy(BOOTSTRAP_PATH, valid_content / "mcp" / "bootstrap.py")
    (valid_content / "mcp" / "launch.py").write_text(
        "import sys\nsys.stdout.write('stub-launch-ok\\n')\n",
        encoding="utf-8",
    )

    unread_current.chmod(0)
    try:
        env = os.environ.copy()
        env["HOME"] = str(tmp_path / "home")
        env["ORCA_USER_DATA_PATH"] = str(user_data)
        elsewhere = tmp_path / "elsewhere"
        os.makedirs(env["HOME"], exist_ok=True)
        elsewhere.mkdir()
        args = _manifest_start_command()
        proc = subprocess.run(
            [sys.executable, "-c", args[1]],
            cwd=str(elsewhere),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    finally:
        unread_current.chmod(0o644)

    assert proc.returncode == 0, proc.stderr.decode("utf-8")
    assert proc.stdout.decode("utf-8") == "stub-launch-ok\n"


def test_bootstrap_finder_one_match(tmp_path):
    root = str(tmp_path / "plugins")
    os.makedirs(root)
    expected = _write_install(root, "local.cubesandbox", "cubesandbox", pretty=True)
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


def test_bootstrap_finder_skips_broken_neighbor_and_leftover_hash(tmp_path):
    root = str(tmp_path / "plugins")
    os.makedirs(root)
    expected = _write_install(root, "local.cubesandbox", "cubesandbox", pretty=True)
    leftover = os.path.join(root, "local.cubesandbox", "hash-old")
    os.makedirs(os.path.join(leftover, "mcp"))
    with open(os.path.join(leftover, "orca-plugin.json"), "w", encoding="utf-8") as handle:
        handle.write('{\n  "id": "cubesandbox"\n}\n')
    with open(os.path.join(leftover, "mcp", "launch.py"), "w", encoding="utf-8") as handle:
        handle.write("# leftover launcher\n")
    broken = os.path.join(root, "broken.plugin", "hash-broken")
    os.makedirs(broken)
    with open(os.path.join(root, "broken.plugin", "current"), "w", encoding="utf-8") as handle:
        handle.write("hash-broken\n")
    with open(os.path.join(broken, "orca-plugin.json"), "w", encoding="utf-8") as handle:
        handle.write("{not-json")
    _write_install(root, "other.plugin", "other-plugin")

    matches = bootstrap.find_launches([root])
    assert matches == [expected]
