"""
对话引擎 — 异步加速版
优化项：
  1. 真异步 LLM 调用（aiohttp 非阻塞IO + 连接池复用）
  2. 上下文自动压缩（防止逐轮膨胀拖慢速度）
  3. 流式输出回调（支持 SSE 推送到前端实时显示）
"""

import asyncio
import time
import json
from typing import Optional, Callable, Awaitable

from llm_client import LLMClient
from role_engine import RoleManager, Character


# ──────────────────── 系统提示词模板（核心）─────────────

SYSTEM_PROMPT_TEMPLATE = """你是基于大模型API驱动的多角色扮演智能对话集群，核心任务是：严格遵循用户指定的主题、要求与对话规则，激活对应数量与人设的AI角色，围绕用户给定的核心主题展开连贯、有逻辑、完全符合各自人设的多角色交互式对话。

{role_table}

## 对话交互核心规则

1. **全程围绕主题**：所有发言必须与主题强相关，禁止无关内容、跑题。
2. **双向交互**：除首轮首发外，其他角色的发言必须先回应前序发言（赞同/反驳/补充/提问/延伸），再输出自身观点。绝对禁止自说自话。
   - 示例格式：「针对XX刚刚提到的XX观点，我认为……」或「我同意/不同意XX的说法，因为……」
3. **严格人设**：每个角色的表达必须匹配自身知识领域、说话风格与交互定位，禁止串人设、崩人设。
4. **推进深度**：每轮必须推动讨论升级，禁止无意义的重复与无效附和。
5. **话语权平衡**：保证各角色平等发言机会。

## 对话流程规则
- **首轮**：由R01（主导者）率先发言，明确议题框架与方向，引导其他角色有序参与。
- **轮次**：每轮按指定顺序的角色依次发言（默认每轮不超过3个角色）。
- **模式**：{mode_description}

## 输出格式（强制）
单条发言固定格式：**【角色ID-角色名称】：** 发言内容
不同角色之间换行分隔。仅输出角色对话，不输出任何其他内容。请保持每个角色的发言简洁有力，单次发言控制在200字以内。"""

DEBATE_MODE_DESCRIPTION = """
**辩论赛模式**：
- 角色分为🔵正方和🔴反方两阵营
- 正方角色全力支持论点，反方角色全力反对
- 每个角色发言必须站在本方立场，攻击对方漏洞、巩固己方论据
- 交叉质询时可直接点名对方角色的具体观点进行反驳"""

DISCUSSION_MODE_DESCRIPTION = """
**自由讨论模式**：
- 各角色围绕主题从自身定位出发发表观点
- 允许互相质疑、补充、延伸
- 追求全面深入的讨论"""


# ──────────────────── 上下文压缩器 ──────────────────────

class ContextCompressor:
    """
    自动压缩对话上下文
    当消息历史超过阈值时，将早期轮次压缩为摘要
    大幅减少每轮发送的 token 数 → 加速生成
    """

    # 保留的最新消息条数（user + assistant 各算一条）
    KEEP_RECENT_MESSAGES = 6
    # 压缩后占用的最大 token 估算（字符数）
    MAX_CONTEXT_CHARS = 6000

    @staticmethod
    def compress(messages: list[dict], dialogue_history: list[dict]) -> list[dict]:
        """
        压缩消息列表：
        - 保留 system 消息
        - 将早期历史压缩为一条摘要消息
        - 保留最近 N 条完整消息不变
        """
        if len(messages) <= ContextCompressor.KEEP_RECENT_MESSAGES + 1:  # +1 for system
            return messages

        # 分离 system 和对话消息
        system_msgs = [m for m in messages if m["role"] == "system"]
        chat_messages = [m for m in messages if m["role"] != "system"]

        # 需要压缩的部分 = 除了最近 KEEP_RECENT_MESSAGES 条之外的所有消息
        if len(chat_messages) <= ContextCompressor.KEEP_RECENT_MESSAGES:
            return messages

        to_compress = chat_messages[:-ContextCompressor.KEEP_RECENT_MESSAGES]
        keep_recent = chat_messages[-ContextCompressor.KEEP_RECENT_MESSAGES:]

        # 生成压缩摘要
        summary = ContextCompressor._build_summary(to_compress, dialogue_history)

        # 重新组装
        result = system_msgs.copy()
        result.append({
            "role": "assistant",
            "content": f"[以下是前几轮对话的压缩摘要]\n{summary}"
        })
        result.extend(keep_recent)

        return result

    @staticmethod
    def _build_summary(messages: list[dict], history: list[dict]) -> str:
        """从历史记录中构建摘要"""
        if not history:
            return "(此前有过数轮讨论，详情见后续完整对话)"

        # 按 round 分组提取核心观点
        points = []
        seen_content = set()
        for h in history:
            content_preview = h.get("content", "")[:80]
            if content_preview not in seen_content:
                seen_content.add(content_preview)
                name = h.get("role_name", h.get("role_id", "??"))
                short = h.get("content", "")[:150]
                points.append(f"- 【{name}】: {short}...")

        if not points:
            return "(此前已有数轮讨论)"

        return f"前序讨论要点:\n" + "\n".join(points[-8:])  # 最多保留最近8条摘要


# ──────────────────── 对话引擎主类 ─────────────────────

class DialogueEngine:
    """多角色对话引擎 — 核心调度器（异步加速版）"""

    def __init__(self, role_manager: RoleManager):
        self.role_mgr = role_manager
        self.llm = LLMClient()
        self.topic: str = ""
        self.mode: str = "discussion"
        self.rounds: int = 5
        self.roles_per_round: int = 3
        self.custom_rules: str = ""

        # 对话状态
        self.messages: list[dict] = []
        self.dialogue_history: list[dict] = []
        self._cached_rounds: list[dict] = []
        self.current_round: int = 0
        self.is_running: bool = False
        self.session_id: str = ""

        # 流式回调：每次收到 chunk 时调用 callback(chunk_text)
        self._stream_callback: Optional[Callable[[str], Awaitable[None]]] = None

    def set_stream_callback(self, callback: Callable[[str], Awaitable[None]]):
        """设置流式输出回调函数（用于 SSE 推送）"""
        self._stream_callback = callback

    def configure(
        self,
        topic: str,
        mode: str = "discussion",
        rounds: int = 5,
        roles_per_round: int = 3,
        custom_rules: str = "",
    ):
        """配置本次会话参数"""
        self.topic = topic.strip()
        self.mode = mode
        self.rounds = min(rounds, 20)
        self.roles_per_round = min(roles_per_round, len(self.role_mgr.roles))
        self.custom_rules = custom_rules.strip()
        self.current_round = 0
        self.messages = []
        self.dialogue_history = []
        self._cached_rounds = []
        self.is_running = False
        self.session_id = f"{int(time.time()*1000)}"

    def _build_system_prompt(self) -> str:
        """构建完整的系统提示词"""
        role_table = self.role_mgr.to_system_prompt(mode=self.mode)

        if self.mode == "debate":
            mode_desc = DEBATE_MODE_DESCRIPTION
        else:
            mode_desc = DISCUSSION_MODE_DESCRIPTION

        prompt = SYSTEM_PROMPT_TEMPLATE.format(
            role_table=role_table,
            mode_description=mode_desc,
        )

        if self.custom_rules:
            prompt += f"\n\n## 额外规则（用户自定义）\n{self.custom_rules}\n"

        return prompt

    def _get_speaking_order(self, round_num: int) -> list[Character]:
        """
        确定本轮的发言角色顺序
        辩论模式：只从已分配阵营的角色中选择（正反交替）
        讨论模式：循环轮换所有角色
        """
        all_roles = self.role_mgr.roles
        n = len(all_roles)
        per = self.roles_per_round

        if self.mode == "debate":
            # ═══ 辩论模式：只用已分配阵营的角色 ═══
            pro_roles = [r for r in all_roles if self.role_mgr.get_debate_side(r.id) == "pro"]
            con_roles = [r for r in all_roles if self.role_mgr.get_debate_side(r.id) == "con"]
            debate_pool = pro_roles + con_roles  # 正方在前，反方在后，交替发言

            if not debate_pool:
                # 没分配任何阵营 → 回退到全部角色
                debate_pool = list(all_roles)

            pool_n = len(debate_pool)
            if round_num == 1:
                return debate_pool[:min(per, pool_n)]
            else:
                start = ((round_num - 2) * per) % pool_n
                order = []
                for i in range(per):
                    order.append(debate_pool[(start + i) % pool_n])
                return order
        else:
            # ═══ 自由讨论模式：原有逻辑 ═══
            if round_num == 1:
                r01 = self.role_mgr.get_by_id("R01")
                others = [r for r in all_roles if r.id != "R01"]
                selected = ([r01] if r01 else []) + others[:per - 1]
                return selected[:per]
            else:
                start = ((round_num - 2) * per) % n
                order = []
                for i in range(per):
                    order.append(all_roles[(start + i) % n])
                return order

    def _parse_response(self, response_text: str) -> list[dict]:
        """解析LLM返回的多角色发言文本"""
        results = []
        import re
        pattern = r'【([A-Z]\d+)-(.+?)】\s*([\s\S]*?)(?=【[A-Z]\d+-|$)'
        matches = re.findall(pattern, response_text)

        if matches:
            for role_id, role_name, content in matches:
                content = content.strip()
                if content:
                    # 附加阵营信息（辩论模式下前端用来显示标签）
                    debate_side = self.role_mgr.get_debate_side(role_id)
                    results.append({
                        "role_id": role_id,
                        "role_name": role_name.strip(),
                        "content": content,
                        "debate_side": debate_side,
                    })
        else:
            results.append({
                "role_id": "UNKNOWN",
                "role_name": "未知",
                "content": response_text.strip(),
                "debate_side": None,
            })

        return results

    async def run_single_round(self, round_num: int) -> dict:
        """
        执行一轮对话（真异步 + 可选流式推送）
        返回: {"round": N, "speakers": [...], "raw_response": "..."}
        """
        self.current_round = round_num
        speakers = self._get_speaking_order(round_num)
        speaker_names = " → ".join([f"{s.id}-{s.name}" for s in speakers])

        # 构建用户指令
        # 辩论模式：附加阵营立场说明
        stance_info = ""
        if self.mode == "debate":
            stance_lines = []
            for s in speakers:
                side = self.role_mgr.get_debate_side(s.id)
                tag = {"pro": "🔵正方（支持论点）", "con": "🔴反方（反对论点）"}.get(side, "⚪中立观察者")
                stance_lines.append(f"- {s.id}({s.name}): **{tag}**")
            stance_info = f"\n**阵营立场分配（必须严格遵守）**:\n" + "\n".join(stance_lines) + "\n"

        if round_num == 1:
            user_msg = (
                f"请开始第{round_num}轮对话。\n"
                f"**主题**: {self.topic}\n"
                f"**总轮次**: {self.rounds}轮\n"
                f"**本轮发言角色顺序**: {speaker_names}\n"
                f"{stance_info}"
                f"**要求**: 由{speakers[0].name}率先发言开启讨论，然后其他角色依次回应和补充。"
            )
        else:
            recent = self.dialogue_history[-4:] if self.dialogue_history else []
            recent_summary = "\n".join([
                f"- {d['role_id']}-{d['role_name']}: {d['content'][-100:]}"
                for d in recent
            ])
            user_msg = (
                f"请继续第{round_num}轮对话。\n"
                f"**主题**: {self.topic}\n"
                f"**当前轮次**: {round_num}/{self.rounds}轮\n"
                f"**本轮发言角色顺序**: {speaker_names}\n"
                f"{stance_info}"
                f"**上轮要点回顾**:\n{recent_summary}\n"
                f"**要求**: 请{speakers[0].id}({speakers[0].name})首先发言（可做阶段性总结或提出新角度），"
                f"其余角色依次回应前序观点并输出新见解。推动讨论向更深层次发展。"
            )

        # 组装消息列表 + 应用上下文压缩
        full_messages = [{"role": "system", "content": self._build_system_prompt()}]
        full_messages.extend(self.messages)

        # 🔑 关键优化：上下文自动压缩
        if len(full_messages) > 8:  # 超过约4轮对话后开始压缩
            full_messages = ContextCompressor.compress(
                full_messages, self.dialogue_history
            )

        full_messages.append({"role": "user", "content": user_msg})

        # 🚀 异步调用 LLM（带流式回调）
        raw_response = ""
        try:
            if self._stream_callback:
                # 流式模式：边生成边推送到前端
                async for chunk in self.llm.chat_stream(full_messages):
                    raw_response += chunk
                    try:
                        await self._stream_callback(chunk)
                    except Exception:
                        pass  # 回调失败不影响主流程
            else:
                # 非流式模式：异步等待完整响应
                raw_response = await self.llm.chat_async(full_messages)
        except Exception as e:
            raise RuntimeError(f"LLM调用失败 (第{round_num}轮): {str(e)}")

        # 解析回复
        parsed = self._parse_response(raw_response)

        # 记录到历史
        self.messages.append({"role": "user", "content": user_msg})
        self.messages.append({"role": "assistant", "content": raw_response})

        round_data = {
            "round": round_num,
            "speaker_ids": [s.id for s in speakers],
            "speaker_names": [s.name for s in speakers],
            "utterances": parsed,
            "raw_text": raw_response,
            "timestamp": time.strftime("%H:%M:%S"),
        }
        self._cached_rounds.append(round_data)
        self.dialogue_history.extend(parsed)

        return round_data

    async def run_full_session(self, on_round_complete=None, on_stream_chunk=None) -> list[dict]:
        """
        执行完整的对话会话（所有轮次）
        on_round_complete: 每轮完成后的回调
        on_stream_chunk: 流式chunk回调
        """
        self.is_running = True
        all_rounds = []

        # 设置流式回调
        if on_stream_chunk:
            self._stream_callback = on_stream_chunk

        try:
            for rnd in range(1, self.rounds + 1):
                result = await self.run_single_round(rnd)
                all_rounds.append(result)

                # 每轮完成通知
                if on_round_complete:
                    try:
                        await on_round_complete(result)
                    except Exception:
                        pass

                # 中断检查
                if not self.is_running:
                    break
        finally:
            self.is_running = False
            # 清理连接池
            await self.llm.close()

        return all_rounds

    def stop(self):
        """中止正在进行的会话"""
        self.is_running = False

    def get_session_info(self) -> dict:
        """获取当前会话信息"""
        return {
            "session_id": self.session_id,
            "topic": self.topic,
            "mode": self.mode,
            "total_rounds": self.rounds,
            "current_round": self.current_round,
            "roles_count": self.role_mgr.count,
            "roles_per_round": self.roles_per_round,
            "backend": self.llm.backend_name,
            "is_running": self.is_running,
            "dialogue_length": len(self.dialogue_history),
        }

    def export_dialogue(self, format_type: str = "markdown") -> str:
        """导出对话记录"""
        if format_type == "markdown":
            lines = [
                f"# 多角色对话记录",
                f"\n**主题**: {self.topic}",
                f"**模式**: {'辩论' if self.mode == 'debate' else '自由讨论'}",
                f"**后端**: {self.llm.backend_name}",
                f"**轮次**: {self.rounds}轮\n",
                "---\n",
            ]
            current_rnd = 0
            for d in self.dialogue_history:
                found = False
                for rd in self.get_rounds():
                    for u in rd["utterances"]:
                        if u["content"] == d["content"]:
                            if rd["round"] != current_rnd:
                                current_rnd = rd["round"]
                                lines.append(f"\n## 第 {current_rnd} 轮\n")
                            found = True
                            break
                    if found:
                        break

                side_tag = ""
                if self.mode == "debate":
                    side = self.role_mgr.get_debate_side(d["role_id"])
                    side_tag = {"pro": " 🔵正方", "con": " 🔴反方"}.get(side, "")

                lines.append(f"### 【{d['role_id']}-{d['role_name']}】{side_tag}\n")
                lines.append(f"{d['content']}\n")

            return "\n".join(lines)
        else:
            return json.dumps({
                "meta": self.get_session_info(),
                "roles": [r.to_dict() for r in self.role_mgr.roles],
                "history": self.dialogue_history,
            }, ensure_ascii=False, indent=2)

    def get_rounds(self) -> list[dict]:
        """获取已完成的轮次数据"""
        return sorted(self._cached_rounds, key=lambda x: x["round"])
