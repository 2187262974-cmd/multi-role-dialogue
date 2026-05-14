# 🎭 Multi-Role Dialogue System

<p align="center">
  <strong>多角色扮演交互式 AI 对话系统 — Web 版 v2.0</strong><br>
  <em>让多个 AI 角色围绕你指定的主题自动展开连贯、有逻辑、强互动的对话或辩论</em>
</p>

<p align="center">
  <a href="#-功能特性">功能特性</a> •
  <a href="#-快速开始">快速开始</a> •
  <a href="#-使用指南">使用指南</a> •
  <a href="#-项目架构">项目架构</a> •
  <a href="#-api-接口">API 接口</a> •
  <a href="#%EF%B8%8F-license">License</a>
</p>

---

## ✨ 功能特性

| 特性 | 描述 |
|------|------|
| 🤖 **多角色自动对话** | 内置5个默认角色，支持自定义任意数量角色，自动轮流发言 |
| ⚔️ **辩论模式** | 正反方阵营分配，攻防式辩论，角色严格按立场发言 |
| 📦 **Skill 导入** | 一键扫描 SKILL.md 人物文件，自动转换为系统角色 |
| 🌐 **现代化 Web UI** | 暗色主题界面 + SSE 流式实时输出（打字机效果） |
| 🔌 **三后端支持** | 智谱 GLM / 火山引擎方舟 / OpenAI 兼容接口，自由切换 |
| ⚡ **异步加速** | aiohttp 非阻塞调用 + 连接池复用 + 上下文自动压缩 |
| 📥 **导出功能** | 支持导出为 HTML / JSON / Markdown |
| 💻 **跨平台** | Windows / macOS / Linux 均可运行 |

---

## 🚀 快速开始

### 前置要求

- **Python 3.8+**（推荐 3.10+）
- 一个 LLM API Key（三选一）：
  - [智谱 AI GLM](https://open.bigmodel.cn/)（推荐）
  - [火山引擎方舟](https://console.volcengine.com/ark/)
  - [OpenAI](https://platform.openai.com/) 或任何兼容接口

### 第1步：克隆项目

```bash
git clone https://github.com/你的用户名/multi-role-dialogue.git
cd multi-role-dialogue
```

### 第2步：安装依赖

```bash
pip install -r requirements.txt
```

> 依赖清单：`flask` `requests` `python-dotenv` `aiohttp`

### 第3步：配置 API Key

```bash
# 复制配置模板
cp .env.example .env

# 编辑 .env，填入你的 API Key（三选一）
```

**编辑 `.env` 文件：**

```env
# ═══ 方式 A：智谱 GLM（推荐）═══
ZHIPU_API_KEY=你的API_Key
GLM_MODEL=glm-5-turbo

# ═══ 方式 B：火山引擎方舟 ═══
# VOLCENGINE_API_KEY=你的API_Key
# VOLCENGINE_APP_ID=你的App_ID
# VOLCENGINE_MODEL=doubao-pro-32k

# ═══ 方式 C：OpenAI 兼容接口 ═══
# OPENAI_API_KEY=你的Key
# OPENAI_BASE_URL=https://api.openai.com/v1
# OPENAI_MODEL=gpt-4o
```

### 第4步：启动服务

**Windows：**
```bash
# 双击 start.bat 或在终端运行：
start.bat
```

**Linux / macOS：**
```bash
chmod +x start.sh
./start.sh
```

**或者直接用 Python 启动：**
```bash
python app.py
```

### 第5步：打开浏览器

访问 **http://localhost:5000** 即可看到对话界面。

---

## 📖 使用指南

### 基本流程（自由讨论模式）

1. 在左侧「⚙️ 配置」面板输入**讨论主题**
2. 选择**模式**（自由讨论/辩论）、**轮次数**、**每轮发言角色数**
3. 可选填写**额外规则**
4. 点击 **🚀 启动会话** → 再点击 **▶️ 开始执行**
5. 观看角色自动对话（文字实时流式输出）
6. 完成后可 **📥 导出** 为文件

### 辩论模式

1. 切换到左侧「⚔️ 辩论」标签页
2. 将角色分别分配到 **🔵 正方阵营** 和 **🔴 反方阵营**
3. 只有已分配的角色会上场参与辩论，正反交替发言
4. 回到配置面板 → 模式切换为 **辩论赛** → 启动

### 导入自定义角色（Skill）

1. 进入左侧「📦 导入 Skill」标签页
2. 点击 **扫描目录** → 选择包含 SKILL.md 文件的角色文件夹
3. 预览角色信息 → 确认导入
4. 新角色即可用于后续对话和辩论

> **Skill 文件规范**：每个角色一个文件夹，内含 `SKILL.md` 和 `_meta.json`。

### 自定义角色

1. 进入左侧「👥 角色」标签页
2. 点击 **➕ 新增角色**，填写7个维度：

| 维度 | 说明 | 示例 |
|------|------|------|
| 角色ID | 唯一标识 | `R06` |
| 名称 | 显示名称 | `哲学家` |
| 核心人设 | 性格与背景 | 苏格拉底式追问者 |
| 知识领域 | 专业方向 | 西方哲学史 |
| 说话风格 | 语言特点 | 善用反问与类比 |
| 交互定位 | 在讨论中的角色 | 质疑思辨者 |
| 禁忌边界 | 不应做的事 | 不给确定答案 |

---

## 🏗️ 项目架构

### 目录结构

```
multi-role-dialogue/
├── app.py                # Flask 主应用入口 + REST API + SSE 流式推送
├── config.py             # 全局配置管理（从 .env 读取）
├── llm_client.py         # LLM 统一客户端（同步 + 异步流式双模式）
├── dialogue_engine.py    # 对话调度引擎（轮次控制/上下文压缩/提示词构建）
├── role_engine.py        # 角色引擎（默认库 + CRUD + 辩论阵营管理）
├── skill_importer.py     # SKILL.md 人物文件导入器
│
├── templates/
│   └── index.html        # Web 前端单页应用（暗色主题 + SSE 实时渲染）
│
├── exports/              # 导出的对话记录（git 忽略）
│   └── .gitkeep
│
├── .env.example          # 环境变量模板
├── .gitignore            # Git 忽略规则
├── requirements.txt      # Python 依赖
├── start.bat             # Windows 一键启动脚本
├── start.sh              # Linux/macOS 一键启动脚本
├── LICENSE               # MIT 开源许可证
└── README.md             # 本文档
```

### 数据流架构

```
┌─────────────┐    HTTP/SSE    ┌──────────────────┐
│  浏览器前端   │ ◄────────────► │   Flask (app.py)  │
│ index.html   │               │   API 路由层      │
└─────────────┘               └────────┬─────────┘
                                        │
                               ┌────────▼─────────┐
                               │ DialogueEngine     │
                               │ 对话调度器          │
                               │ ├ 轮次控制          │
                               │ ├ 上下文压缩         │
                               │ └ 提示词构建         │
                               └────────┬─────────┘
                                        │
                               ┌────────▼─────────┐
                               │ LLMClient          │
                               │ 统一调用层          │
                               │ ├ 智谱 GLM          │
                               │ ├ 火山引擎           │
                               │ └ OpenAI 兼容       │
                               └──────────────────┘
```

### 默认角色体系

| ID | 名称 | 功能定位 | 说话风格 |
|----|------|----------|----------|
| R01 | 主导者 | 开场、控场、拉回话题、总结 | 结构清晰，善于引导 |
| R02 | 专家顾问 | 专业观点、数据支撑 | 严谨引用，权威视角 |
| R03 | 质疑思辨者 | 发现漏洞、风险推演 | 反问为主，逆向思维 |
| R04 | 实践落地者 | 执行方案、步骤拆解 | 务实具体，注重可行 |
| R05 | 跨界创新者 | 打破框架、跨界类比 | 跳跃思维，增量思路 |

---

## 🔌 API 接口

所有接口前缀为 `/api/`，返回 JSON 格式。

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | `/status` | 服务状态 & 已加载角色列表 |
| POST | `/dialogue/start` | 创建对话会话（传入 topic, mode, rounds 等） |
| POST | `/dialogue/run` | 启动后台对话执行（返回 stream_url） |
| GET | `/dialogue/stream` | **SSE 流式端点**（实时推送 chunk / round_complete / session_complete） |
| GET | `/dialogue/poll` | 轮询对话进度（兼容模式） |
| POST | `/dialogue/stop` | 中断正在进行的对话 |
| GET | `/roles` | 获取全部角色信息 |
| POST | `/roles` | 新增/更新角色 |
| DELETE | `/roles/<id>` | 删除指定角色 |
| POST | `/roles/debate-team` | 设置辩论正反方阵营 |
| GET | `/skills/scan` | 扫描目录下的 Skill 文件 |
| POST | `/skills/import` | 导入指定 Skill 为角色 |
| GET | `/export/json` | 导出完整记录为 JSON |
| GET | `/export/markdown` | 导出完整记录为 Markdown |

### 示例：启动一场辩论

```bash
curl -X POST http://localhost:5000/api/dialogue/start \
  -H "Content-Type: application/json" \
  -d '{
    "topic": "浪漫主义是否超越新古典主义",
    "mode": "debate",
    "rounds": 5,
    "roles_per_round": 2,
    "pro_ids": ["R01", "R05"],
    "con_ids": ["R03", "R04"]
  }'
```

---

## 🔧 配置说明

通过 `.env` 文件调整所有参数：

```env
# ── 服务器 ──
HOST=localhost        # 监听地址
PORT=5000            # 监听端口
DEBUG=true           # 调试模式

# ── 对话参数 ──
DEFAULT_ROUNDS=5     # 默认轮数
MAX_ROUNDS=20        # 最大轮数上限
TEMPERATURE=0.7      # 模型创意度 (0~2)
TOP_P=0.9            # Top-P 采样
MAX_TOKENS=1500      # 单角色单次最大输出 token 数
```

---

## ⚠️ 注意事项

1. **API 费用**：每次对话会消耗 LLM API 调用量，轮次越多消耗越大
2. **Token 限制**：单次输出上限默认 1500 tokens，可在 `.env` 中调整 `MAX_TOKENS`
3. **角色数量**：建议 2-8 个角色，过多会导致单次输出截断
4. **浏览器兼容**：需要现代浏览器（Chrome / Firefox / Edge 最新版）以支持 SSE
5. **安全提醒**：`.env` 包含你的 API Key，已被 `.gitignore` 排除，请勿手动提交

---

## 🤝 贡献指南

欢迎提交 Issue 和 Pull Request！

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/amazing-feature`)
3. 提交更改 (`git commit -m 'Add some amazing feature'`)
4. 推送到分支 (`git push origin feature/amazing-feature`)
5. 提交 Pull Request

---

## 📄 License

本项目基于 [MIT License](LICENSE) 开源协议发布。

---

<p align="center">
  Made with ❤️ using Flask + AI<br>
  <sub>If this project helps you, give it a ⭐!</sub>
</p>
