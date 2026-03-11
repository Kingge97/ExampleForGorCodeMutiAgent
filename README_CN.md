# ExampleForGorCodeMutiAgent

本示例用于演示 GorCode 的多代理（multi-agent）支持方式，包括子代理配置、子代理的子代理配置，以及 MCP 的启动方式。

**目录结构**
- `MCP_PIC/`：独立的 MCP 图片服务器，供 `visual_designer` 使用。
- `workspace/.gorcode/config.json`：GorCode 项目级配置（模型、默认代理、MCP 等）。
- `workspace/.gorcode/agents/*.md`：代理定义文件（含 YAML 头部配置）。
- `workspace/app_describe/`：演示用输入素材。

**配置子代理**
每个代理都是 `workspace/.gorcode/agents/` 下的 Markdown 文件，YAML 头部常用字段如下：
- `name`：代理名称，委派时使用。
- `mode`：主代理用 `primary`，子代理用 `subagent`。
- `tools`：该代理可用的工具。
- `allowsubagents`：该代理允许委派的子代理列表。

主代理示例：
```yaml
---
name: architect
description: Primary architect agent coordinating app planning and delegation.
mode: primary
default: true
tools: acceptall
allowsubagents: ["visual_designer", "frontend_architect", "backend_architect", "explore"]
---
```

**配置子代理的子代理**
如果某个子代理需要继续委派，给它的 `allowsubagents` 写入允许委派的代理名称，并确保这些代理文件存在。

子代理示例：
```yaml
---
name: backend_architect
mode: subagent
allowsubagents: ["coder", "tester", "explore"]
---
```

二级子代理示例：
```yaml
---
name: coder
mode: subagent
allowsubagents: ["explore"]
---
```

**MCP 启动**
本项目使用 stdio 方式连接 MCP。GorCode 从 `workspace/.gorcode/config.json` 读取配置：

```json
{
  "mcpServers": {
    "mcp_pic": {
      "command": "python",
      "args": ["../MCP_PIC/mcp_pic_server.py"]
    }
  }
}
```

也可以在 `ExampleForGorCodeMutiAgent` 目录手动启动 MCP：
```bash
python MCP_PIC/mcp_pic_server.py
```

如需 TCP 模式：
```bash
python MCP_PIC/mcp_pic_server.py --tcp --host 127.0.0.1 --port 20050
```
