"""
Skill导入器 — 将蒸馏好的 SKILL.md 人物文件 自动转换为对话系统的角色(Character)
支持批量扫描、智能字段映射、预览确认
"""

import os
import re
import json
from pathlib import Path
from typing import Optional
from dataclasses import dataclass

from role_engine import Character


@dataclass
class SkillImportResult:
    """单次导入结果"""
    source_path: str           # SKILL.md 所在目录
    skill_name: str            # 技能名称（如 wordsworth-perspective）
    character: Optional[Character] = None  # 转换后的角色对象
    warnings: list[str] = None   # 导入过程中的警告信息
    raw_meta: dict = None       # 原始meta.json内容

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []


class SkillImporter:
    """
    从 SKILL.md 文件自动提取角色信息的核心解析器
    
    映射关系：
    ┌─────────────────────┬──────────────────────────┐
    │ SKILL.md 字段        │ Character 字段            │
    ├─────────────────────┼──────────────────────────┤
    │ _meta.json.name      │ 角色ID前缀               │
    │ _meta.json.subject   │ 角色名称                 │
    │ 身份卡"我是谁"        │ persona (核心人设)        │
    │ 核心心智模型          │ persona 补充             │
    │ 表达DNA (style)      │ style (说话风格)         │
    │ 智识谱系/知识领域     │ knowledge (知识领域)     │
    │ 角色扮演规则          │ position (交互定位)      │
    │ 诚实边界/反模式       │ boundaries (禁忌边界)    │
    └─────────────────────┴──────────────────────────┘
    """

    def __init__(self, skills_base_dir: str = None):
        """
        skills_base_dir: 存放skill子目录的根目录
                        默认为项目所在目录的上级（即包含所有skill文件夹的目录）
        """
        if skills_base_dir:
            self.skills_base_dir = Path(skills_base_dir)
        else:
            # 默认：与 multi-role-dialogue 同级目录
            self.skills_base_dir = Path(__file__).parent.parent

    def discover_skills(self) -> list[dict]:
        """
        扫描目录下所有包含 SKILL.md 的子目录
        返回: [{"path": "...", "name": "...", "has_meta": bool}]
        """
        results = []
        for item in sorted(self.skills_base_dir.iterdir()):
            skill_dir = self.skills_base_dir / item
            if not skill_dir.is_dir():
                continue
            sk_md = skill_dir / "SKILL.md"
            if not sk_md.exists():
                continue
            meta_file = skill_dir / "_meta.json"
            meta_name = ""
            meta_subject = ""
            has_meta = meta_file.exists()
            if has_meta:
                try:
                    with open(meta_file, "r", encoding="utf-8") as f:
                        meta = json.load(f)
                    meta_name = meta.get("name", "")
                    meta_subject = meta.get("subject", "")
                except Exception:
                    pass
            results.append({
                "dir": str(skill_dir),
                "name": meta_name or item,
                "subject": meta_subject,
                "has_meta": has_meta,
            })
        return results

    def import_skill(self, skill_dir: str) -> SkillImportResult:
        """
        将单个skill目录完整解析为Character对象
        
        参数:
            skill_dir: 包含 SKILL.md 的目录路径
            
        返回:
            SkillImportResult (含character或warnings)
        """
        result = SkillImportResult(
            source_path=skill_dir,
            skill_name=Path(skill_dir).name,
        )

        sk_md_path = os.path.join(skill_dir, "SKILL.md")
        meta_path = os.path.join(skill_dir, "_meta.json")

        if not os.path.exists(sk_md_path):
            result.warnings.append(f"未找到 SKILL.md")
            return result

        # ── 1. 读取原始文件 ──
        with open(sk_md_path, "r", encoding="utf-8") as f:
            sk_content = f.read()

        # 读取meta
        meta = {}
        if os.path.exists(meta_path):
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                result.raw_meta = meta
            except Exception as e:
                result.warnings.append(f"_meta.json读取失败: {e}")

        # ── 2. 提取各字段 ──
        role_id = self._extract_id(skill_dir, meta)
        name = self._extract_name(sk_content, meta)
        persona = self._extract_persona(sk_content, meta)
        knowledge = self._extract_knowledge(sk_content, meta)
        style = self._extract_style(sk_content, meta)
        position = self._extract_position(sk_content, meta)
        boundaries = self._extract_boundaries(sk_content, meta)

        # ── 3. 构建Character ──
        character = Character(
            id=role_id,
            name=name,
            persona=persona,
            knowledge=knowledge,
            style=style,
            position=position,
            boundaries=boundaries,
        )
        result.character = character
        return result

    def batch_import(self, skill_dirs: list[str]) -> tuple[list[Character], list[SkillImportResult]]:
        """批量导入多个skill，返回成功的角色列表和所有详细结果"""
        characters = []
        results = []
        for sd in skill_dirs:
            r = self.import_skill(sd)
            results.append(r)
            if r.character:
                characters.append(r.character)
        return characters, results

    # ══════════════════════ 字段提取方法 ══════════════════════

    def _extract_id(self, skill_dir: str, meta: dict) -> str:
        """生成角色ID，格式如 W01, S02 等"""
        base_name = meta.get("name", Path(skill_dir).name).split("-")[0]
        # 取首字母大写 + 编号（简单策略）
        prefix = base_name[0].upper() if base_name else "S"
        # 用hash避免重复但保持可读性
        short_hash = abs(hash(skill_dir)) % 100
        return f"{prefix}{short_hash:02d}"

    def _extract_name(self, content: str, meta: dict) -> str:
        """提取角色名称"""
        # 优先从meta取
        subject = meta.get("subject", "")
        if subject:
            # 提取名字部分（去掉括号内的补充）
            name = re.sub(r'\s*[\(（].*?[\)）]\s*', '', subject).strip()
            if name:
                return name

        # 其次从身份卡"我是谁"中提取
        m = re.search(r'我是谁[^\n]*\n\s*(.+)', content)
        if m:
            first_line = m.group(1).strip()
            if first_line:
                # 取第一句话的核心名词短语
                name_m = re.search(r'我(?:是|叫)?(.{2,20}?)(?:[，,。]|$)', first_line)
                if name_m:
                    return name_m.group(1).strip()
                return first_line[:30]

        # 兜底
        desc = meta.get("description", "")
        return desc.split("的")[0][:20] if desc else meta.get("name", "未命名角色")

    def _extract_persona(self, content: str, meta: dict) -> str:
        """提取核心人设——从身份卡和心智模型综合"""
        parts = []

        # 1. 身份卡 - 我是谁
        identity_match = re.search(
            r'我是一名?(.+?)(?:，|。|，|我叫)',
            content, re.DOTALL
        )
        if identity_match:
            parts.append(identity_match.group(1).strip().replace("\n", ""))

        # 2. 核心心智模型标题 + 一句话总结
        model_pattern = r'### 模型\d+[^\n]*\n\*\*一句话\*\*[^\n]*：([^\n]+)'
        models = re.findall(model_pattern, content)
        if models:
            parts.append(f"核心思维模型({len(models)}个)：{'；'.join(models)}")

        # 3. meta描述
        desc = meta.get("description", "")
        if desc and len(desc) > 10:
            parts.append(desc)

        return "\n".join(parts)[:500]

    def _extract_knowledge(self, content: str, meta: dict) -> str:
        """提取知识领域"""
        parts = []

        # 智识谱系中的影响者
        influence_section = re.search(r'## 智识谱系[\s\S]*?(?=## |\Z)', content)
        if influence_section:
            influences = re.findall(r'[^\w](\w+[^(\n]*(?=\s*─))', influence_section.group(0))
            if influences:
                parts.append(f"智识渊源：{'、'.join(influences[:8])}")

        # 心智模型的应用场景标签
        apps = re.findall(r'应用.*?当问题涉及\*\*(.*?)\*\*时', content)
        if apps:
            parts.append(f"擅长分析：{'、'.join(set(apps))}")

        # 关键作品
        works = re.findall(r'《(.+?)》', content[:3000])
        unique_works = list(dict.fromkeys(works))  # 去重保序
        if unique_works:
            parts.append(f"代表作：《{"》《".join(unique_works[:6])}》")

        return "\n".join(parts) if parts else meta.get("description", "通用知识背景")

    def _extract_style(self, content: str, meta: str) -> str:
        """提取说话风格（从表达DNA）"""
        style_parts = []
        dna_section = re.search(r'## 表达DNA[\s\S]*?(?=## |\Z)', content)

        if dna_section:
            dna_text = dna_section.group(0)

            # 句式风格
            sent = re.search(r'### 句式[\s\S]*?(?=### |\Z)', dna_text)
            if sent:
                bullet_lines = re.findall(r'- \*\*(.+?)\*\*[：:](.+)', sent.group(0))
                for label, detail in bullet_lines[:3]:
                    style_parts.append(f"{label}：{detail.strip()}")

            # 词汇特征
            vocab = re.search(r'### 词汇[\s\S]*?(?=### |\Z)', dna_text)
            if vocab:
                high_freq = re.search(r'高频标志性词汇[^\n]*\n([^\n]+)', vocab.group(0))
                if high_freq:
                    keywords = re.findall(r'\b[a-zA-Z]{4,}\b', high_freq.group(1))
                    if keywords:
                        style_parts.append(f"常用关键词：{', '.join(keywords[:15])}")

                avoid = re.search(r'刻意避免[^\n]*\n([^\n]+)', vocab.group(0))
                if avoid:
                    style_parts.append(f"避用：{avoid.group(1).strip()[:60]}")

            # 节奏
            rhythm = re.search(r'### 节奏[\s\S]*?(?=### |\Z)', dna_text)
            if rhythm:
                opening = re.search(r'开头方式[^\n]*(.+)', rhythm.group(0))
                if opening:
                    style_parts.append(f"开头特点：{opening.group(1).strip()[:60]}")

            # 幽默感
            humor = re.search(r'### 幽默[\s\S]*?(?=### |\Z)', dna_text)
            if humor:
                humor_desc = re.sub(r'### 幽默\n?', '', humor.group(0)).strip()[:80]
                if humor_desc:
                    style_parts.append(f"幽默感：{humor_desc}")

        # 角色扮演规则中的语气描述
        tone_match = re.search(
            r'直接用此人的语气[^。\n]*[。。\n](.{20,100})',
            content
        )
        if tone_match:
            style_parts.insert(0, f"语气基调：{tone_match.group(1).strip()}")

        return "\n".join(style_parts) if style_parts else (
            f"{meta.get('description', '自然表达').split('的')[0]}的典型语言风格"
        )

    def _extract_position(self, content: str, meta: dict) -> str:
        """提取交互定位"""
        # 从决策启发式中提炼功能定位
        heuristics = re.findall(r'### \d+[.\s]*【(.+?)】', content)
        if heuristics:
            positions_map = []
            for h in heuristics[:5]:
                positions_map.append(h)
            return f"基于{len(heuristics)}条决策启发式提供深度分析：{'；'.join(positions_map)}"

        # 从用途说明中找
        usage = re.search(r'用途[：:]*(.+?)(?:\n|$)', content)
        if usage:
            return usage.group(1).strip()

        return "以该人物的独特视角分析问题、审视决策、提供反馈"

    def _extract_boundaries(self, content: str, meta: dict) -> str:
        """提取禁忌边界"""
        bounds = []

        # 诚实边界
        honesty = re.search(r'## 诚实边界([\s\S]*?)(?=## |\Z)', content)
        if honesty:
            items = re.findall(r'- \*\*(.+?)\*\*[：:](.+)', honesty.group(0))
            for label, detail in items:
                bounds.append(f"{label}：{detail.strip()}")
            if len(bounds) > 5:
                bounds = bounds[:5]
                bounds.append("...（详见原文件诚实边界章节）")

        # 反模式/拒绝
        reject = re.finditer(r'🚫\s+(.+)', content)
        for r in reject:
            bound_text = r.group(1).strip()
            if len(bound_text) < 50:
                bounds.append(f"反模式：{bound_text}")

        # 不确定区域
        unsure = re.findall(r'⚡\s+(.+)', content)
        for u in unsure[:3]:
            bounds.append(f"内在矛盾：{u.strip()}")

        # 免责声明
        disclaim = re.search(r'免责声明[^\n]*[：:](.+)', content)
        if disclaim:
            bounds.insert(0, f"身份声明：{disclaim.group(1).strip()[:80]}")

        return "\n".join(bounds) if bounds else (
            "基于公开信息重构演绎，非本人原话；超出资料范围的问题需谨慎作答"
        )
