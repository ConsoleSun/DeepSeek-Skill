#!/usr/bin/env python3
"""本地视觉 MCP Server —— 把 Ollama 多模态模型暴露为 MCP 工具，供 Claude Code 识图。

DeepSeek 后端没有原生图片识别能力，本 server 桥接本地 Ollama 视觉模型
（默认 qwen3-vl:8b，可用 VISION_MODEL 覆盖），提供 analyze_image 工具。

提示词策略（实测：8B 视觉模型在「密集图 + 长指令」下容易空转/注意力崩溃）：
  1. 默认提示词保持简短聚焦；
  2. 调用方传入的提示词过长(>100 字符)时，自动先跑一遍「短概览」再答主问题，分节返回；
  3. 任何一次调用返回空输出 → 自动用更短的概览提示词重试（最多 3 次）；
  4. 复杂定位问题建议外部拆分：先问概览，再单独问「X 在哪/读某段文字」。

注册到 Claude Code（项目根 .mcp.json 已配置）：mcpServers.vision。
依赖：mcp（FastMCP）、httpx。项目 .venv 已含。
"""
import base64
import os
from pathlib import Path

# httpx 在新版 mcp 依赖中更名为 httpx2，两者 API 一致，兼容回退
try:
    import httpx
except ImportError:
    import httpx2 as httpx
from mcp.server.fastmcp import FastMCP

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("VISION_MODEL", "qwen3-vl:8b")

# 简短默认提示词：避免长指令 + 密集图导致的空输出
DEFAULT_PROMPT = "简要描述这张图片：主体是什么、什么布局、有哪些可见的文字或元素。"
# 概览/兜底提示词：短、聚焦，用于先了解全局或空输出时重试
_OVERVIEW_PROMPT = "这张图大致是什么？用两三句话概括主体、布局和可见文字或元素类型。"
# 二次兜底：更简单
_SIMPLE_PROMPT = "这张图里有什么？列出主要文字和元素。"

mcp = FastMCP("ollama-vision")


def _ask(model: str, b64: str, prompt: str, timeout: int = 180) -> str:
    """单次调用 Ollama，返回识别文本（可能为空串，不抛异常给调用方）。"""
    body = {"model": model, "prompt": prompt, "images": [b64], "stream": False}
    try:
        with httpx.Client(timeout=timeout) as c:
            r = c.post(f"{OLLAMA_URL}/api/generate", json=body)
            r.raise_for_status()
            return (r.json().get("response") or "").strip()
    except httpx.HTTPError as e:
        return f"[视觉模型调用失败: {e}]"


def _resolve_b64(image_path: str | None, image_base64: str | None) -> str | None:
    """解析输入为纯 base64；失败返回 None。"""
    if image_path:
        p = Path(image_path).expanduser()
        if not p.is_file():
            return None
        return base64.b64encode(p.read_bytes()).decode()
    if image_base64:
        b64 = image_base64.split(",", 1)[-1].strip()
        return b64 or None
    return None


@mcp.tool()
def analyze_image(
    image_path: str | None = None,
    image_base64: str | None = None,
    prompt: str = DEFAULT_PROMPT,
    model: str = DEFAULT_MODEL,
) -> str:
    """用本地多模态模型识别一张图片。image_path（本地文件路径）与 image_base64 二选一。

    参数:
      image_path:   本地图片文件的绝对路径（优先）
      image_base64: 图片的 base64 编码字符串（可含 data:image/...;base64, 前缀）
      prompt:       想让模型回答什么。提示词建议简短聚焦；过长时会自动先出概览再回答。
      model:        Ollama 视觉模型名（默认 qwen3-vl:8b）
    返回: 模型的识别/描述结果（长提示词会分节返回【概览】+【回答】）。
    """
    b64 = _resolve_b64(image_path, image_base64)
    if b64 is None:
        return "错误：必须提供有效的 image_path 或 image_base64，且文件必须存在。"

    user_prompt = (prompt or DEFAULT_PROMPT).strip()
    parts = []

    # 策略 1：长提示词 → 先跑短概览，给后续回答提供全局上下文
    if len(user_prompt) > 100:
        ov = _ask(model, b64, _OVERVIEW_PROMPT)
        if ov and not ov.startswith("["):
            parts.append(f"【概览】{ov}")

    # 策略 2：主问题（原样保留，不截断用户意图）
    ans = _ask(model, b64, user_prompt)

    # 策略 3：空输出自动重试（短概览 → 更简单的文字枚举），最多再补 2 次
    if not ans or ans.startswith("["):
        for fb in (_OVERVIEW_PROMPT, _SIMPLE_PROMPT):
            if ans and not ans.startswith("["):
                break
            ans = _ask(model, b64, fb)

    if ans and not ans.startswith("["):
        parts.append(f"【回答】{ans}")

    if not parts:
        return "（视觉模型无输出，请重试或换更简洁的提示词）"
    return "\n\n".join(parts)


if __name__ == "__main__":
    mcp.run()
