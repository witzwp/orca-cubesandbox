# Contributing

This file is the contributing guide for [witzwp/orca-cubesandbox](https://github.com/witzwp/orca-cubesandbox). Use this document for this repository.

## Development setup

The plugin runtime uses only the Python standard library. Do not add third-party packages to `caller.py`, `lib/`, or `mcp/`. Development tools live in `requirements-dev.txt` and are not loaded by the plugin.

Use Python 3.9 or 3.12:

```sh
python3 -m pip install -r requirements-dev.txt
```

Keep the sources compatible with Python 3.9.

## Local CI checks

GitHub Actions runs these checks on every push and pull request to `main`. Run the same checks locally before you open a change:

```sh
python3 -m compileall -q caller.py lib mcp tests scripts
python3 -m ruff check .
python3 -m pytest
python3 scripts/check_commit_quality.py
orca plugin validate .
```

CI uses Python 3.9 on `ubuntu-22.04` and Python 3.12 on `ubuntu-latest`. Unit tests mock HTTP and do not need a live CubeSandbox cluster.

## Secrets and local cluster addresses

Do not commit API keys, tokens, passwords, `.env` files, or other secrets. Put cluster credentials only in the process environment.

Do not put this Mac's Lima MCP addresses in the public plugin manifest. `orca-plugin.json` must not contain `E2B_API_URL`, `CUBE_PROXY_URL`, or any other machine-local cluster URL. The public client defaults stay at the usual CubeSandbox local port. Document a developer's own cluster in the environment, not in the committed manifest.

`python3 scripts/check_commit_quality.py` fails when the manifest contains this Mac's Lima address markers or when committed files look like secrets.

## MCP start path

Orca stores MCP `args` as written and does not rewrite a relative script path to the plugin directory. `orca plugin validate` also rejects an `mcpServers` args entry that is not a single line.

The committed start command is a one-line `python3 -c` locator. It selects plugin directories whose names end with `.cubesandbox`, reads only that directory's `current` content hash, and runs the current install's `mcp/bootstrap.py`. It ignores leftover content-hash folders, skips missing or unreadable plugin roots, `current` files, and `mcp/bootstrap.py` files, and does not use `exec`, lambda helpers, subprocess, or a nested Python reader. `mcp/bootstrap.py` reads each current `orca-plugin.json` `id`, selects the unique cubesandbox install, and runs that install's `mcp/launch.py`. A source checkout can still be started with an absolute path to `mcp/launch.py`.

## Pull requests

Open a pull request against `main`. Keep MCP tool names and cluster default behavior unchanged unless the change is intentional and documented. Do not commit generated caches, virtualenvs, or local Orca plugin state.
