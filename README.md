# CubeSandbox Orca 插件

这个项目让 bot 在本机 CubeSandbox 里跑一条命令，并把结果拿回来。示例业务是：检查集群健康，从就绪模板创建 sandbox，执行一条命令，返回 stdout、stderr 和退出码，然后删除 sandbox。命令失败时也会删除。

代码面向 GitHub 仓库 `witzwp/orca-cubesandbox`。示例业务由专门的 CubeSandbox bot 通过本插件的 MCP 工具执行。

## 目录

- `orca-plugin.json`：Orca 插件清单，通过 `contributes.mcpServers` 提供本地 stdio MCP 服务
- `mcp/launch.py`：从插件目录启动 MCP 服务，不依赖 agent 的当前工作目录
- `mcp/server.py`：MCP 服务，工具为 `cubesandbox_health` 和 `cubesandbox_run_command`
- `caller.py`：不安装插件也能跑同样业务的调用脚本
- `lib/cubesandbox.py`：调用 CubeAPI 和 CubeProxy 的本地客户端

## 指向本机集群

本机 Lima 虚拟机 `cubesandbox` 已经在跑。从这台 Mac 访问：

- CubeAPI：`http://127.0.0.1:23000`
- CubeProxy：`http://127.0.0.1`（Lima 已把 guest 的 80 端口转到本机）
- 就绪模板：`tpl-4649fc431a6f4ffe838591a0`

客户端从环境变量读取配置：

- `E2B_API_URL`：CubeAPI 地址，默认 `http://127.0.0.1:23000`
- `E2B_API_KEY`：API key。未设置时不发送 `X-API-Key`
- `CUBE_TEMPLATE_ID`：模板 ID，默认上面的就绪模板
- `CUBE_PROXY_URL` 或 `E2B_SANDBOX_URL`：CubeProxy 地址，默认 `http://127.0.0.1`

访问 `127.0.0.1` 时客户端会绕过本机 HTTP 代理。不要把 API key 或其他密钥写进源码、README 或日志。MCP 清单里的 `env` 只放上述非机密默认值。

## bot 怎么调用

专用 bot 执行示例业务：在 sandbox 里跑一条命令并返回结果。插件还没装好时，直接跑调用脚本：

```sh
python3 caller.py
python3 caller.py 'uname -a'
```

脚本把结果打成 JSON，默认命令是 `uname -a`。

插件安装后，打开了 Your MCP servers 的 agent 会看到：

- `cubesandbox_health`
- `cubesandbox_run_command`，参数 `command` 可选，默认 `uname -a`

MCP 服务自己从环境读取 API 地址和 key。清单里的 `env` 不含密钥。启动命令不依赖当前工作目录，并同时支持按行分隔的 JSON 和 Content-Length 两种 stdio 帧格式。

## 本地检查

```sh
/Applications/Orca.app/Contents/Resources/bin/orca plugin validate .
python3 caller.py
```

插件文件变更后，需要所有者重新批准，Orca 才会安装新版本。
