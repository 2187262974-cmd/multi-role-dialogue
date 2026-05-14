@echo off
chcp 65001 >nul 2>&1
title Multi-Role Dialogue System v2.0-async

echo ╔════════════════════════════════════════════╗
echo ║   🎭 Multi-Role Dialogue v2.0-async        ║
echo ║   多角色对话系统 — 一键启动               ║
echo ╚════════════════════════════════════════════╝
echo.

cd /d "%~dp0"

:: ── 检测 Python 命令（兼容不同安装方式）──
where python >nul 2>nul && set "PY_CMD=python" || (
    where py >nul 2>nul && set "PY_CMD=py" || (
        echo [错误] 未找到 Python，请先安装 Python 3.8+
        pause & exit /b 1
    )
)

:: 检查依赖
%PY_CMD% -c "import flask, aiohttp, requests" >nul 2>nul || (
    echo [检查] 缺少依赖，正在自动安装...
    %PY_CMD% -m pip install -r requirements.txt -q
)

:: 清理旧进程
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :5000 ^| findstr LISTENING') do (
    echo [清理] 发现占用5000端口的进程 PID: %%a，正在终止...
    taskkill /PID %%a /F >nul 2>&1
)

:: 启动服务
echo [启动] 正在拉起对话服务器...
echo [地址] http://localhost:5000
echo.
echo ──────────────────────────────────────────────
echo   ✅ 服务就绪后请打开浏览器访问上方地址
echo   按 Ctrl+C 可停止服务器
echo ──────────────────────────────────────────────
echo.

%PY_CMD% app.py

pause
