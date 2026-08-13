#!/usr/bin/env bash
# claude-local-vision 卸载：移除 venv、skill 目录，并从 .mcp.json / settings.local.json 移除 vision 条目
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="${PWD}"
VENV_DIR="${HOME}/.claude/local-vision-venv"
SKILL_DIR="${HOME}/.claude/skills/vision"

echo "==> 移除 skill 目录 ${SKILL_DIR}"
rm -rf "${SKILL_DIR}"

echo "==> 移除 venv ${VENV_DIR}"
rm -rf "${VENV_DIR}"

echo "==> 清理 .mcp.json 中的 vision server"
python3 - "${PROJECT_DIR}/.mcp.json" <<'PYEOF' || true
import json, sys
path = sys.argv[1]
try:
    data = json.load(open(path))
except (FileNotFoundError, json.JSONDecodeError):
    raise SystemExit(0)
servers = data.get("mcpServers", {})
if "vision" in servers:
    del servers["vision"]
    if not servers:
        data.pop("mcpServers", None)
    json.dump(data, open(path, "w"), indent=2, ensure_ascii=False)
    print("    ✓ 已移除 vision server")
PYEOF

echo "==> 清理 .claude/settings.local.json 中的 vision hook"
python3 - "${PROJECT_DIR}/.claude/settings.local.json" <<'PYEOF' || true
import json, sys
path = sys.argv[1]
try:
    data = json.load(open(path))
except (FileNotFoundError, json.JSONDecodeError):
    raise SystemExit(0)
hooks = data.get("hooks", {})
entries = hooks.get("UserPromptSubmit", [])
kept = [
    e for e in entries
    if not (e.get("hooks") and any("save_pasted_image" in (hh.get("command") or "") for hh in e["hooks"]))
]
if len(kept) != len(entries):
    if kept:
        hooks["UserPromptSubmit"] = kept
    else:
        hooks.pop("UserPromptSubmit", None)
        if not hooks:
            data.pop("hooks", None)
    json.dump(data, open(path, "w"), indent=2, ensure_ascii=False)
    print("    ✓ 已移除 vision hook")
PYEOF

echo ""
echo "✅ 已卸载。请打开 /mcp 与 /hooks 重载，或重启 Claude Code 会话使其完全生效。"
