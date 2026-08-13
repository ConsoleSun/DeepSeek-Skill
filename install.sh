#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════
# claude-local-vision 一键安装
#   - 创建独立 venv 并安装 mcp(视觉 MCP server 依赖)
#   - 安装 skill + server + hook 脚本到 ~/.claude/skills/vision/
#   - 合并写入项目 .mcp.json(注册 vision MCP server)
#   - 合并写入项目 .claude/settings.local.json(注册粘贴图 hook)
#   - 检测 Ollama 与视觉模型(缺失则给出提示)
# 用法: bash install.sh        (在要安装的项目根目录运行)
# ═══════════════════════════════════════════════════════════════
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="${PWD}"
VENV_DIR="${HOME}/.claude/local-vision-venv"
SKILL_DIR="${HOME}/.claude/skills/vision"
OLLAMA_URL="${OLLAMA_URL:-http://localhost:11434}"
VISION_MODEL="${VISION_MODEL:-qwen3-vl:8b}"

echo "==> 1/5 安装依赖 (mcp 包 → ${VENV_DIR})"
if [ ! -x "${VENV_DIR}/bin/python" ]; then
  python3 -m venv "${VENV_DIR}"
fi
# mcp 锁 <2: v2 重构后 mcp.server.fastmcp API 位置变更, 1.x 经实测与 FastMCP 兼容
"${VENV_DIR}/bin/pip" install --quiet "mcp>=1.28,<2" httpx
PYTHON_BIN="${VENV_DIR}/bin/python"
echo "    ✓ mcp 就绪"

echo "==> 2/5 安装 skill + server + hook 脚本 → ${SKILL_DIR}"
mkdir -p "${HOME}/.claude/skills"
rm -rf "${SKILL_DIR}"
cp -r "${REPO_DIR}/skill/vision" "${SKILL_DIR}"
mkdir -p "${SKILL_DIR}/server" "${SKILL_DIR}/scripts"
cp "${REPO_DIR}/server/vision_server.py" "${SKILL_DIR}/server/vision_server.py"
cp "${REPO_DIR}/scripts/save_pasted_image.py" "${SKILL_DIR}/scripts/save_pasted_image.py"
SERVER_PATH="${SKILL_DIR}/server/vision_server.py"
HOOK_SCRIPT="${SKILL_DIR}/scripts/save_pasted_image.py"
echo "    ✓ skill 已安装"

echo "==> 3/5 注册 MCP server → ${PROJECT_DIR}/.mcp.json"
"${PYTHON_BIN}" - "${PROJECT_DIR}/.mcp.json" "${PYTHON_BIN}" "${SERVER_PATH}" "${OLLAMA_URL}" "${VISION_MODEL}" <<'PYEOF'
import json, sys
path, py, server, ollama_url, model = sys.argv[1:6]
data = {}
try:
    data = json.load(open(path))
except (FileNotFoundError, json.JSONDecodeError):
    pass
servers = data.setdefault("mcpServers", {})
servers["vision"] = {
    "command": py,
    "args": [server],
    "env": {"OLLAMA_URL": ollama_url, "VISION_MODEL": model},
}
json.dump(data, open(path, "w"), indent=2, ensure_ascii=False)
print("    ✓ .mcp.json 已注册 vision server")
PYEOF

echo "==> 4/5 注册粘贴图 hook → ${PROJECT_DIR}/.claude/settings.local.json"
mkdir -p "${PROJECT_DIR}/.claude"
"${PYTHON_BIN}" - "${PROJECT_DIR}/.claude/settings.local.json" "${PYTHON_BIN}" "${HOOK_SCRIPT}" <<'PYEOF'
import json, sys
path, py, hook = sys.argv[1:4]
data = {}
try:
    data = json.load(open(path))
except (FileNotFoundError, json.JSONDecodeError):
    pass
cmd = f"{py} {hook}"
hooks = data.setdefault("hooks", {})
entries = hooks.get("UserPromptSubmit", [])
exists = any(
    h.get("hooks") and any(hh.get("command") == cmd for hh in h["hooks"])
    for h in entries
)
if not exists:
    entries.append({"hooks": [{"type": "command", "command": cmd, "timeout": 10}]})
    hooks["UserPromptSubmit"] = entries
json.dump(data, open(path, "w"), indent=2, ensure_ascii=False)
print("    ✓ settings.local.json 已注册 UserPromptSubmit hook")
PYEOF

echo "==> 5/5 检测 Ollama 与视觉模型"
if curl -s --max-time 5 "${OLLAMA_URL}/api/tags" | grep -qi "\"${VISION_MODEL}\""; then
  echo "    ✓ Ollama 在线, 视觉模型 ${VISION_MODEL} 存在"
else
  echo "    ⚠ 未检测到模型 ${VISION_MODEL} @ ${OLLAMA_URL}"
  echo "      请确认: 1) Ollama 已启动  2) 已拉取视觉模型: ollama pull ${VISION_MODEL}"
  echo "      查看本机可用模型: ollama list | grep -iE 'vl|llava|vision'"
fi

echo ""
echo "✅ 安装完成!"
echo ""
echo "下一步(让 MCP 与 hook 生效):"
echo "  1. 打开 /mcp 确认 vision server 已连接(或重启 Claude Code 会话)"
echo "  2. 打开 /hooks 重载 hook 配置(或重启会话)"
echo "  3. 之后往对话框粘贴图片, 即可让 Claude 读图"
echo "  卸载: bash ${REPO_DIR}/uninstall.sh"
