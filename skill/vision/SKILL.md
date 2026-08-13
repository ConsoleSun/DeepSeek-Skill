---
name: vision
description: 用本地 Ollama 多模态模型识别图片（粘贴图自动保存 + analyze_image MCP 工具）。当用户粘贴图片、或要求"读图/看图/识别图片/这张图里有什么"时使用。
---

# Local Vision（本地视觉识别）

本 skill 让 Claude 能"看到"图片：把图片交给本地 Ollama 视觉模型（如 `qwen3-vl:8b`），
返回文字识别结果，全程不走云端、数据不出本机。

## 什么时候用

- 用户往对话框**粘贴了一张图片**（你会看到 `[Unsupported Image]` 占位符——后端模型无原生视觉）
- 用户要求"看图/读图/识别这张图/分析这张截图/图里是什么/XX 在第几行"等

## 图片从哪来

粘贴的图片会被 **UserPromptSubmit hook 自动保存**，路径由环境变量
`CLAUDE_VISION_DIR` 决定（默认 `/tmp/claude_images/latest.png`）。

- 若看到 `[Unsupported Image]`，先检查该路径是否已更新（hook 应已保存）：
  `ls -la ${CLAUDE_VISION_DIR:-/tmp/claude_images}/latest.png`
- 若 hook 未生效（未重载配置），手动提取最新粘贴图：
  `python <skill目录>/scripts/save_pasted_image.py --latest`
  （脚本扫描最近会话记录，把最新粘贴图存到 `latest.png` 并打印路径）
- 用户给了本地文件路径：直接用该路径调用 `analyze_image`。

## 怎么读（关键：提示词策略）

调用视觉 MCP 工具 `analyze_image(image_path=..., prompt=...)`。

**提示词纪律（实测 8B 视觉模型在"密集图 + 长指令"下会空转/注意力崩溃）：**

1. **提示词要短、一次只问一件事**（<100 字符最佳）。
2. **复杂图先做概览**：先短提示词"这张图大致是什么？概括主体、布局、可见文字/元素。"
3. **再聚焦追问**：基于概览，单独问"X 在哪"、"读出第 X 部分的文字"、"这个表格列了什么"。
4. **长提示词会自动分节**：工具内置了">100 字符自动先概览再回答 + 空输出自动重试"，
   但你主动拆短效果最好。
5. 识别结果返回"（视觉模型无输出）"时：换更短的提示词重试，或改用概览类问题。

## 配置（环境变量）

- `OLLAMA_URL`：Ollama 地址，默认 `http://localhost:11434`
- `VISION_MODEL`：视觉模型名，默认 `qwen3-vl:8b`（`ollama list` 查看本机可用模型）

## 故障排查

- `analyze_image` 返回调用失败 → 检查 Ollama 是否在跑：`curl http://localhost:11434/api/tags`
- 无输出/空转 → 提示词改短、改概览；或换模型（如 `llava:7b`）
- hook 未自动保存图片 → 提示用户重载配置（`/hooks` 菜单或重启会话），或用 `--latest` 手动提取
