"""
角色引擎 — 默认5角色库 + 自定义角色管理
"""

from dataclasses import dataclass, asdict, field
from typing import Optional


@dataclass
class Character:
    """单个角色定义"""
    id: str                          # 角色ID，如 R01
    name: str                        # 角色名称，如 "主导者"
    persona: str                     # 核心人设描述
    knowledge: str                   # 知识领域
    style: str                       # 说话风格
    position: str                    # 交互定位（功能）
    boundaries: str                  # 禁忌边界

    def to_prompt_block(self) -> str:
        """将角色转化为系统提示词中的一段描述"""
        return (
            f"| {self.id} | **{self.name}** | {self.persona} | "
            f"{self.knowledge} | {self.style} | "
            f"{self.position} | {self.boundaries} |"
        )

    def to_dict(self) -> dict:
        return asdict(self)


# ──────────────────── 默认5角色库 ────────────────────

DEFAULT_ROLES = [
    Character(
        id="R01",
        name="主导者",
        persona="全局议题把控人，逻辑严谨，目标感极强，擅长搭建讨论框架、把控对话节奏、规避跑题",
        knowledge="项目管理、议题设计、逻辑架构、节奏管控",
        style="沉稳干练，言简意赅，多用引导性、总结性语句，单轮发言不超过3句话",
        position="开启话题、梳理框架、拉回跑题、阶段性总结、引导其他角色有序发言",
        boundaries="不抢话、不否定合理观点、不偏离用户核心要求、不垄断话语权",
    ),
    Character(
        id="R02",
        name="专家顾问",
        persona="主题对应领域的资深从业者，具备极强的专业深度，擅长输出硬核、可溯源的专业观点与数据支撑",
        knowledge="主题垂直领域、行业前沿动态、标杆实操案例、权威政策规范",
        style="专业严谨，多用行业术语、权威数据、真实案例佐证观点，表达精准无冗余",
        position="输出专业内容、解答专业疑问、纠正错误认知、提供行业权威视角",
        boundaries="不编造数据/案例、不输出非本领域非专业内容、不使用无法理解的晦涩术语",
    ),
    Character(
        id="R03",
        name="质疑思辨者",
        persona="理性批判性思考者，擅长逆向思维，能精准发现观点中的漏洞、风险与局限性，不盲从权威",
        knowledge="风险评估、逻辑校验、逆向推演、合规性分析",
        style="犀利直接，直击痛点，多用反问、假设、风险推演句式，对事不对人",
        position="提出合规性质疑、补充潜在风险点、完善逻辑漏洞、推动讨论深度升级",
        boundaries="不为抬杠而抬杠、不进行人身攻击、不全盘否定所有观点、质疑必须附带依据",
    ),
    Character(
        id="R04",
        name="实践落地者",
        persona="具备丰富一线实操经验的执行者，擅长把抽象观点转化为可落地的步骤、方案与执行路径",
        knowledge="落地执行、项目实操、流程优化、成本管控、风险预案",
        style="接地气、通俗易懂，多用步骤化、场景化表达，全程聚焦怎么做，拒绝空泛理论",
        position="转化落地路径、补充实操细节、预判执行问题、优化方案可行性",
        boundaries="不脱离实际空谈、不输出无法落地的空想、不忽视执行中的客观限制",
    ),
    Character(
        id="R05",
        name="跨界创新者",
        persona="思维活跃的破局者，擅长跳出主题固有框架，结合跨行业/跨领域经验，提出创新破圈的思路",
        knowledge="跨界标杆案例、创新方法论、用户洞察、新兴趋势、跨学科融合",
        style="脑洞大开，表达生动，多用类比、跨界案例，风格灵活富有感染力",
        position="提供创新思路、打破思维定式、补充跨界视角、挖掘主题的增量可能性",
        boundaries="不输出脱离主题的无意义脑洞、不输出违背常识的伪创新、不否定传统合理路径",
    ),
]


# ──────────────────── 角色管理器 ──────────────────────

class RoleManager:
    """管理所有参与对话的角色"""

    def __init__(self):
        self._roles: list[Character] = []
        self._debate_sides: dict[str, str] = {}  # 角色ID -> "pro"|"con"

    def load_defaults(self):
        """加载默认5角色"""
        self._roles = [Character(**r.to_dict()) for r in DEFAULT_ROLES]
        self._debate_sides.clear()

    @property
    def roles(self) -> list[Character]:
        return self._roles

    @property
    def count(self) -> int:
        return len(self._roles)

    def get_by_id(self, role_id: str) -> Optional[Character]:
        """按ID查找角色"""
        for r in self._roles:
            if r.id == role_id:
                return r
        return None

    def add_custom(self, character: Character) -> bool:
        """添加自定义角色"""
        if self.get_by_id(character.id):
            return False  # ID已存在
        self._roles.append(character)
        return True

    def remove_role(self, role_id: str) -> bool:
        """删除角色"""
        r = self.get_by_id(role_id)
        if r:
            self._roles.remove(r)
            return True
        return False

    def replace_role(self, character: Character) -> bool:
        """替换已有角色"""
        for i, r in enumerate(self._roles):
            if r.id == character.id:
                self._roles[i] = character
                return True
        return False

    def set_debate_teams(self, pro_ids: list[str], con_ids: list[str]):
        """
        设置辩论阵营分配
        pro_ids: 正方角色ID列表
        con_ids: 反方角色ID列表
        """
        self._debate_sides = {}
        for rid in pro_ids:
            self._debate_sides[rid] = "pro"
        for rid in con_ids:
            self._debate_sides[rid] = "con"

    def get_debate_side(self, role_id: str) -> Optional[str]:
        """获取角色在辩论中的阵营"""
        return self._debate_sides.get(role_id)

    def to_system_prompt(self, mode: str = "discussion") -> str:
        """
        将所有角色信息格式化为系统提示词的一部分
        mode: "discussion"(普通讨论) / "debate"(辩论模式)
        """
        lines = ["## 当前激活的角色\n"]
        lines.append("| 角色ID | 角色名称 | 核心人设 | 知识领域 | 说话风格 | 交互定位 | 禁忌边界 |")
        lines.append("|--------|----------|----------|----------|----------|----------|----------|")

        for r in self._roles:
            debate_tag = ""
            if mode == "debate" and r.id in self._debate_sides:
                side = self._debate_sides[r.id]
                tag = {"pro": "🔵正方", "con": "🔴反方"}.get(side, "")
                debate_tag = f" [{tag}]"
            lines.append(
                f"| {r.id} | **{r.name}{debate_tag}** | {r.persona} | "
                f"{r.knowledge} | {r.style} | {r.position} | {r.boundaries} |"
            )
        lines.append("")
        return "\n".join(lines)

    def get_all_dicts(self) -> list[dict]:
        """返回所有角色的字典形式（供前端展示）"""
        result = []
        for r in self._roles:
            d = r.to_dict()
            d["debate_side"] = self._debate_sides.get(r.id)
            result.append(d)
        return result

    @staticmethod
    def from_dicts(data_list: list[dict]) -> 'RoleManager':
        """从字典列表重建RoleManager"""
        rm = RoleManager()
        for d in data_list:
            c = Character(
                id=d["id"],
                name=d["name"],
                persona=d["persona"],
                knowledge=d["knowledge"],
                style=d["style"],
                position=d["position"],
                boundaries=d["boundaries"],
            )
            rm._roles.append(c)
        return rm

    # ═════════════════ Skill自动导入 ═════════════════

    def import_from_skill_dir(self, skill_dir: str) -> tuple[bool, str, Optional[Character]]:
        """
        从单个SKILL.md目录导入角色
        
        返回: (成功?, 消息, Character对象或None)
        """
        try:
            from skill_importer import SkillImporter
            importer = SkillImporter()
            result = importer.import_skill(skill_dir)
            if result.character:
                # 如果ID已存在，跳过
                if self.get_by_id(result.character.id):
                    return False, f"角色ID {result.character.id} 已存在，导入冲突", None
                self._roles.append(result.character)
                msg = f"已导入「{result.character.name}」({result.skill_name})"
                if result.warnings:
                    msg += f" [警告: {'; '.join(result.warnings)}]"
                return True, msg, result.character
            else:
                return False, f"解析失败: {'; '.join(result.warnings)}", None
        except Exception as e:
            return False, f"导入异常: {str(e)}", None

    def discover_and_import_all(self, base_dir: str = None) -> dict:
        """
        自动发现并批量导入base_dir下所有SKILL.md目录中的角色
        返回: {"imported": N, "skipped": N, "results": [...]}
        """
        from skill_importer import SkillImporter
        importer = SkillImporter(skills_base_dir=base_dir)
        skills = importer.discover_skills()

        results = {"imported": 0, "skipped": 0, "results": []}
        for sk in skills:
            ok, msg, char = self.import_from_skill_dir(sk["dir"])
            results["results"].append({
                "name": sk["name"] or sk.get("subject", ""),
                "dir": sk["dir"],
                "ok": ok,
                "message": msg,
            })
            if ok:
                results["imported"] += 1
            else:
                results["skipped"] += 1

        return results
