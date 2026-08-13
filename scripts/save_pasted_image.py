#!/usr/bin/env python3
"""粘贴图片自动保存 —— UserPromptSubmit hook + 手动辅助脚本（可移植版）。

作用: 用户在 Claude Code 里粘贴图片时, 后端模型(如 deepseek)无原生视觉, 只能看到
[Unsupported Image]。本脚本把"新粘贴"的图片自动存到固定路径并通知模型, 使模型能通过
本地视觉 MCP 读取图片内容。

可移植性:
  - 输出目录: $CLAUDE_VISION_DIR 或默认 /tmp/claude_images(跨机一致);
  - 会话扫描: ~/.claude/projects/*/*.jsonl 全项目泛化(不写死某个项目名);
  - 无任何硬编码用户路径; 依赖仅标准库(无需第三方包)。

用法:
  hook 模式(由 settings.json 的 UserPromptSubmit hook 调用): 读 stdin JSON, 新图则输出
    hook JSON 的 additionalContext 注入模型上下文; 无新图静默; 始终 exit 0。
  手动模式(模型看到 [Unsupported Image] 时):  python save_pasted_image.py --latest
    扫描最近会话记录, 存最新图并打印路径。
"""
import base64
import hashlib
import json
import os
import sys
import time
from pathlib import Path

OUT_DIR = Path(os.getenv("CLAUDE_VISION_DIR", "/tmp/claude_images"))
OUT_DIR.mkdir(parents=True, exist_ok=True)
LATEST = OUT_DIR / "latest.png"
MARKER = OUT_DIR / ".last_hash"


def find_image_in_obj(obj):
    """递归在 JSON 中找最后一个 image base64 块。"""
    found = None
    if isinstance(obj, dict):
        if obj.get("type") == "image":
            src = obj.get("source") or {}
            if src.get("type") == "base64" and src.get("data"):
                found = {"data": src["data"], "media_type": src.get("media_type") or "image/png"}
        for v in obj.values():
            r = find_image_in_obj(v)
            if r:
                found = r
    elif isinstance(obj, list):
        for v in obj:
            r = find_image_in_obj(v)
            if r:
                found = r
    return found


def _newest_transcript():
    """~/.claude/projects/ 下最近修改的会话 JSONL（全项目泛化）。"""
    newest = None
    for p in sorted(Path.home().glob(".claude/projects/*/*.jsonl"),
                    key=lambda x: x.stat().st_mtime, reverse=True):
        newest = p
        break
    return newest


def scan_transcript_tail_for_latest():
    """读最近会话文件尾部, 返回最后一个用户消息里的图片块(或 None)。"""
    newest = _newest_transcript()
    if not newest:
        return None
    size = newest.stat().st_size
    with newest.open("rb") as f:
        f.seek(max(0, size - 1_000_000))
        tail = f.read().decode("utf-8", errors="ignore")
    for line in reversed(tail.splitlines()):
        try:
            o = json.loads(line)
        except Exception:
            continue
        m = o.get("message") or {}
        if isinstance(m, dict) and m.get("role") == "user" and isinstance(m.get("content"), list):
            r = find_image_in_obj(m["content"])
            if r:
                return r
    return None


def save_image(img) -> int:
    data = base64.b64decode(img["data"])
    LATEST.write_bytes(data)
    (OUT_DIR / f"paste-{time.strftime('%Y%m%d-%H%M%S')}.png").write_bytes(data)
    return len(data)


def main():
    if "--latest" in sys.argv:
        img = scan_transcript_tail_for_latest()
        if img:
            n = save_image(img)
            MARKER.write_text(hashlib.sha256(img["data"].encode()).hexdigest())
            print(f"最新粘贴图片已保存: {LATEST} ({n} bytes, {img['media_type']})")
        else:
            print("会话记录中未找到粘贴图片")
        return

    # hook 模式
    img = None
    try:
        payload = json.load(sys.stdin)
        img = find_image_in_obj(payload)
    except Exception:
        pass
    if img is None:
        img = scan_transcript_tail_for_latest()
    if img is None:
        return

    h = hashlib.sha256(img["data"].encode()).hexdigest()
    if MARKER.exists() and MARKER.read_text() == h:
        return  # 同一张图已处理过, 静默

    n = save_image(img)
    MARKER.write_text(h)
    ctx = (
        f"[粘贴图片已自动保存] 用户刚粘贴了一张图片({img['media_type']}, {n} bytes)，"
        f"已保存到 {LATEST}。若需要识别/分析这张图, 请调用视觉 MCP 工具 analyze_image "
        f"(image_path={LATEST}) 读取内容。"
    )
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": ctx,
        }
    }))


if __name__ == "__main__":
    main()
