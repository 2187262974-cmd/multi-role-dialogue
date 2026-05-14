"""
多角色对话系统 — 配置管理
"""

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """全局配置"""

    # === 服务器配置 ===
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", "5000"))
    DEBUG = os.getenv("DEBUG", "true").lower() == "true"

    # === 对话默认配置 ===
    DEFAULT_ROUNDS = int(os.getenv("DEFAULT_ROUNDS", "5"))
    MAX_ROUNDS = int(os.getenv("MAX_ROUNDS", "20"))
    TEMPERATURE = float(os.getenv("TEMPERATURE", "0.7"))
    TOP_P = float(os.getenv("TOP_P", "0.9"))
    MAX_TOKENS = int(os.getenv("MAX_TOKENS", "1500"))

    # === LLM 后端选择（按优先级）===
    
    # 火山引擎方舟
    VOLCENGINE_API_KEY = os.getenv("VOLCENGINE_API_KEY")
    VOLCENGINE_APP_ID = os.getenv("VOLCENGINE_APP_ID")
    VOLCENGINE_MODEL = os.getenv("VOLCENGINE_MODEL", "doubao-pro-32k")
    HAS_VOLCENGINE = bool(VOLCENGINE_API_KEY)

    # 智谱 GLM (当前默认)
    ZHIPU_API_KEY = os.getenv("ZHIPU_API_KEY")
    GLM_MODEL = os.getenv("GLM_MODEL", "glm-5-turbo")
    HAS_ZHIPU = bool(ZHIPU_API_KEY)

    # OpenAI 兼容接口（通用）
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")
    HAS_OPENAI = bool(OPENAI_API_KEY)

    # 自动检测可用的后端
    @classmethod
    def get_active_backend(cls) -> str:
        """返回当前激活的LLM后端名称"""
        if cls.HAS_VOLCENGINE:
            return "volcengine"
        elif cls.HAS_ZHIPU:
            return "zhipu"
        elif cls.HAS_OPENAI:
            return "openai"
        else:
            return "none"

    @classmethod
    def is_backend_ready(cls):
        """检查是否有可用的后端"""
        return cls.get_active_backend() != "none"
