# claude-local-vision

给 **Claude Code** 接上**本地视觉识别**——让 Claude 能"看到"你粘贴的图片，全程走本地 Ollama，数据不出本机。

适用于：后端模型无原生视觉（如 DeepSeek）、但你本地有 Ollama 多模态模型（`qwen3-vl` / `llava` / `gemma4` 等）的场景。

## 效果

```
你粘贴一张图片 + 提问
  → hook 自动把图存到 /tmp/claude_images/latest.png
  → Claude 自动调用本地视觉 MCP 识别
  → Claude 回答图片内容
```

- 粘贴图片**全自动**（UserPromptSubmit hook），Claude 不再需要你手动给文件路径
- 复杂图片自动**分步提示词**（先概览 → 再聚焦），避免 8B 视觉模型在"密集图+长指令"下空转
- 纯本地：图片只发给本地 Ollama，不上传任何云服务

## 目录结构

```
claude-local-vision/
├── install.sh                    # 一键安装
├── uninstall.sh                  # 卸载
├── skill/vision/SKILL.md         # 给 Claude 的使用指令（含提示词纪律）
├── server/vision_server.py       # 视觉 MCP server（桥接 Ollama）
├── scripts/save_pasted_image.py  # 粘贴图自动保存 hook 脚本
└── mcp.json.template             # .mcp.json 模板
```

## 安装

前置：`Python 3.10+`、`Ollama` 已启动、已拉取一个视觉模型。

```bash
# 1. 进入你的 Claude Code 项目根目录
cd your-project

# 2. 克隆本仓库并运行安装
git clone https://github.com/<your-account>/claude-local-vision
cd claude-local-vision
bash install.sh
```

`install.sh` 会：
1. 创建独立 venv（`~/.claude/local-vision-venv`）并安装 `mcp` 包
2. 安装 skill 到 `~/.claude/skills/vision/`
3. 合并写入项目 `.mcp.json`（注册 `vision` MCP server）
4. 合并写入 `.claude/settings.local.json`（注册粘贴图 hook，幂等不重复）
5. 检测 Ollama 与视觉模型

> 已有 `.mcp.json` / `.claude/settings.local.json` 不会被覆盖，只合并添加。

安装后打开 `/mcp` 和 `/hooks`（或重启 Claude Code 会话）使其生效。

## 使用

装好后直接往对话框粘贴图片即可，或显式说"看这张图 / 图里是什么 / XX 在第几行"。

配置（环境变量）：
- `OLLAMA_URL`：默认 `http://localhost:11434`
- `VISION_MODEL`：默认 `qwen3-vl:8b`（`ollama pull qwen3-vl:8b` 获取）

换模型 / 改地址：改 `.mcp.json` 里 `vision` 的 `env` 后重载 `/mcp`。

## 故障排查

| 现象 | 处理 |
|---|---|
| `analyze_image` 返回调用失败 | 检查 Ollama：`curl http://localhost:11434/api/tags` |
| 识别空转/无输出 | 提示词改短；复杂图先问概览再聚焦 |
| 粘贴图未自动保存 | 重载 `/hooks` 或重启会话；或用 `python ~/.claude/skills/vision/scripts/save_pasted_image.py --latest` 手动提取 |

## 卸载

```bash
cd your-project && bash claude-local-vision/uninstall.sh
```

## License

MIT
