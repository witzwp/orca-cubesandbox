# CubeSandbox Orca plugin

This plugin lets an Orca-launched agent talk to any CubeSandbox cluster: check health, list templates, create a sandbox, run one command, and return stdout, stderr, and the exit code. The sandbox is deleted even if the command fails.

The sample business is: check health, create a sandbox, run one command, return the result, then delete the sandbox.

## Cluster configuration

The client reads cluster settings from the environment. Nothing secret belongs in the plugin manifest.

| Setting | Environment variables | Default |
| --- | --- | --- |
| CubeAPI URL | `E2B_API_URL`, then `CUBE_API_URL` | `http://127.0.0.1:3000` |
| API key | `E2B_API_KEY`, then `CUBE_API_KEY` | unset; no `X-API-Key` header is sent |
| CubeProxy URL | `E2B_SANDBOX_URL`, then `CUBE_PROXY_URL` | derived from the API URL host |
| Template | `CUBE_TEMPLATE_ID`, then `E2B_TEMPLATE_ID` | if unset, `GET /templates` on that cluster |

If the proxy URL is unset, the client uses `http://<api-host>` when the API URL is `http`, and `https://<api-host>` when the API URL is `https`. CubeProxy normally listens on port 80 for HTTP and 443 for HTTPS. Set `E2B_SANDBOX_URL` or `CUBE_PROXY_URL` when the proxy is on another host or port.

If the template ID is unset, the client calls `GET /templates`. It uses the template when exactly one template has status `READY`. If none or more than one READY template exists, the call fails and names `CUBE_TEMPLATE_ID`.

Requests to `localhost`, `127.0.0.1`, and `::1` skip the local HTTP proxy. Other URLs use the normal proxy settings.

Do not put an API key in the manifest, source, README examples, logs, or MCP tool arguments.

### This Mac's Lima cluster

The Lima development cluster on this Mac is not on CubeSandbox's usual local port 3000:

- CubeAPI: `http://127.0.0.1:23000`
- CubeProxy: `http://127.0.0.1`
- One READY template is currently published by that cluster

```sh
export no_proxy=127.0.0.1,localhost
export E2B_API_URL=http://127.0.0.1:23000
export CUBE_PROXY_URL=http://127.0.0.1
```

Leave `CUBE_TEMPLATE_ID` unset to use template discovery, or set it if the cluster later has more than one READY template.

### A usual local CubeSandbox

```sh
export E2B_API_URL=http://127.0.0.1:3000
```

If that cluster needs a key, set `E2B_API_KEY` in the process environment. Do not write the key into a file in this repository.

### A remote cluster

```sh
export E2B_API_URL=http://cube.example:3000
export E2B_SANDBOX_URL=http://cube.example
```

Set `E2B_API_KEY` only in the environment when the cluster requires it. Set `CUBE_TEMPLATE_ID` when the cluster has zero or several READY templates.

## MCP tools

After the plugin is installed and approved, agents with host MCP servers enabled can call:

- `cubesandbox_health` — optional `apiUrl`
- `cubesandbox_list_templates` — optional `apiUrl`
- `cubesandbox_run_command` — optional `command` (default `uname -a`), `timeout`, `apiUrl`, `proxyUrl`, and `templateId`

The MCP server reads the API key from the environment. Tool arguments cannot carry a key.

Health output includes the API URL that was checked.

The MCP start command does not depend on the agent working directory. Orca stores MCP `args` as written and does not rewrite a relative script path to the plugin directory, and `orca plugin validate` rejects an `mcpServers` args entry that is not a single line. The manifest therefore uses a one-line `python3 -c` locator that selects plugin directories whose names end with `.cubesandbox`, reads only that directory's `current` content hash, and runs the current install's `mcp/bootstrap.py`. It ignores leftover content-hash folders and does not read plugin JSON. `mcp/bootstrap.py` then skips broken neighbor plugins, reads each current `orca-plugin.json` `id`, selects the unique cubesandbox install, and runs that install's `mcp/launch.py`. A source checkout can also be started with an absolute path to `mcp/launch.py`.

The server accepts both newline-delimited JSON and Content-Length stdio framing.

## Caller script

The same client rules work without installing the plugin:

```sh
python3 caller.py
python3 caller.py 'uname -a'
python3 caller.py --api-url http://127.0.0.1:3000 --proxy-url http://127.0.0.1 --template-id tpl-example
python3 caller.py --list-templates
```

The script prints JSON. `--api-url`, `--proxy-url`, and `--template-id` override the environment for that run.

## Validate

```sh
orca plugin validate .
```

Orca asks for approval before it loads a plugin that contributes MCP servers.

## Development / CI

See [CONTRIBUTING.md](CONTRIBUTING.md) for local setup, [SECURITY.md](SECURITY.md) for private vulnerability reporting, and [CHANGELOG.md](CHANGELOG.md) for release notes.

The plugin runtime uses only the Python standard library. The same checks that GitHub Actions runs on every push and pull request to `main` can be run locally with Python 3.9 or 3.12:

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m compileall -q caller.py lib mcp tests scripts
python3 -m ruff check .
python3 -m pytest
python3 scripts/check_commit_quality.py
orca plugin validate .
```

CI uses Python 3.9 on `ubuntu-22.04` and Python 3.12 on `ubuntu-latest`. The 3.9 job stays on Ubuntu 22.04 because current `ubuntu-latest` no longer provides CPython 3.9. The checks fail on Python files that do not compile, ruff lint failures, unit test failures, an invalid plugin manifest, and committed files that look like secrets. Unit tests mock HTTP and do not need a live CubeSandbox cluster.
