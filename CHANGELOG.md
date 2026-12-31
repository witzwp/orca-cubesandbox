# Changelog

All notable changes to this plugin are recorded here.

## 0.2.1 - 2026-12-31

Quality release for community open-source listing.

- Add this repository's `CONTRIBUTING.md`, `SECURITY.md`, and `CHANGELOG.md`.
- Move the MCP plugin finder out of the `orca-plugin.json` start command and into `mcp/bootstrap.py`.
- Use a one-line `python3 -c` locator in the manifest that selects plugin directories whose names end with `.cubesandbox`, reads only that directory's `current` content hash, and runs the current install's `mcp/bootstrap.py`.
- Ignore leftover content-hash folders, and skip missing or unreadable plugin roots, `current` files, and `mcp/bootstrap.py` files without `exec`, lambda helpers, subprocess, or a nested Python reader.
- Keep JSON id and uniqueness checks in `mcp/bootstrap.py`, which reads each current `orca-plugin.json` `id` and fails when zero or multiple cubesandbox installs exist.
- Keep the MCP start path independent of the agent working directory, and keep `mcp/launch.py` working for a source checkout started by absolute path.
- Add unit tests for the bootstrap finder: one match, no match, and multiple matches.
- Add GitHub Actions CI, unit tests, ruff, and commit-quality checks.
- Run the Python 3.9 CI job on Ubuntu 22.04.
- Update GitHub Actions majors so checkout and setup-python no longer target deprecated Node 20.

## 0.2.0 - 2026-12-31

- Connect the plugin to any CubeSandbox cluster through environment variables.
- Discover a READY template when `CUBE_TEMPLATE_ID` is unset.
- Find the installed plugin by `orca-plugin.json` id `cubesandbox` after install.
- Remove machine-local Lima MCP environment values from the public manifest.
- Add the Apache-2.0 license.

## 0.1.1 - 2026-12-31

- Let agents start the CubeSandbox MCP server from any working directory.
- Add `mcp/launch.py` so a source checkout can start the server by absolute path.

## 0.1.0 - 2026-12-31

- Add the CubeSandbox Orca plugin and caller for checking health, listing templates, and running one sandbox command.
