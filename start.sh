#!/bin/bash
# ═══════════════════════════════════════
#  🎭 Multi-Role Dialogue v2.0-async
#  多角色对话系统 — Linux/macOS 一键启动
# ═══════════════════════════════════════

set -e
cd "$(dirname "$0")"

echo "╔════════════════════════════════════════════╗"
echo "║   🎭 Multi-Role Dialogue v2.0-async        ║"
echo "║   多角色对话系统 — 一键启动               ║"
echo "╚════════════════════════════════════════════╝"
echo ""

# 检查 Python
if command -v python3 &>/dev/null; then
    PYTHON="python3"
elif command -v python &>/dev/null; then
    PYTHON="python"
else
    echo "❌ 错误：未找到 Python，请先安装 Python 3.8+"
    exit 1
fi

echo "[检测] Python: $($PYTHON --version)"

# 检查依赖
echo "[检查] 正在验证依赖..."
$PYTHON -c "import flask, aiohttp, requests" 2>/dev/null || {
    echo "⚠️  缺少依赖，正在自动安装..."
    $PYTHON -m pip install -r requirements.txt -q
}

# 清理旧进程（如果端口被占用）
if lsof -i :5000 &>/dev/null; then
    echo "[清理] 端口 5000 被占用，正在释放..."
    lsof -ti :5000 | xargs kill -9 2>/dev/null || true
    sleep 1
fi

echo ""
echo "──────────────────────────────────────────────"
echo "  ✅ 服务就绪后请打开浏览器访问:"
echo "  → http://localhost:5000"
echo "  按 Ctrl+C 可停止服务器"
echo "──────────────────────────────────────────────"
echo ""

# 启动服务
exec $PYTHON app.py
