import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Agent Plan API（文生图）
    AGENT_API_KEY: str = os.getenv("AGENT_API_KEY", "")
    ARK_BASE_URL: str = os.getenv("ARK_BASE_URL", "https://ark.cn-beijing.volces.com/api/plan/v3")

    # 标准 API（图生图 / 组图生成）
    ARK_API_KEY: str = os.getenv("ARK_API_KEY", "")
    ARK_STANDARD_BASE_URL: str = os.getenv("ARK_STANDARD_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")

    # 图生图 / 组图专用模型（seedream 5.0 pro 支持图生图和组图）
    IMAGE_MODEL_I2I: str = os.getenv("IMAGE_MODEL_I2I", "doubao-seedream-5-0-pro-260628")

    # 文生图模型
    IMAGE_MODEL: str = os.getenv("IMAGE_MODEL", "doubao-seedream-5.0-lite")

    # ==================== Agnes Image API ====================
    # Agnes Image 2.1 Flash - 支持文生图/图生图，高信息密度优化
    # 文档: https://wiki.agnes-ai.com/
    # 获取 API Key: https://apihub.agnes-ai.com/
    AGNES_API_KEY: str = os.getenv("AGNES_API_KEY", "")
    AGNES_BASE_URL: str = os.getenv("AGNES_BASE_URL", "https://apihub.agnes-ai.com/v1")
    AGNES_IMAGE_MODEL: str = os.getenv("AGNES_IMAGE_MODEL", "agnes-image-2.1-flash")

    # 服务配置
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8765"))

    # 输出配置
    OUTPUT_DIR: Path = Path(os.getenv("OUTPUT_DIR", "output"))
    UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", "output/uploads"))
    DEFAULT_SIZE: str = os.getenv("DEFAULT_SIZE", "2K")
    DEFAULT_FORMAT: str = os.getenv("DEFAULT_FORMAT", "png")
    WATERMARK: bool = os.getenv("WATERMARK", "false").lower() == "true"

    BASE_DIR: Path = Path(__file__).parent
    STATIC_DIR: Path = BASE_DIR / "static"
    HISTORY_FILE: Path = BASE_DIR / "data" / "history.json"

    _PLACEHOLDER_HINTS = ("your_", "your-", "xxx", "placeholder", "change_me", "example")

    @classmethod
    def _is_valid_key(cls, value: str) -> bool:
        """API Key 是否真实有效（过滤空值与示例占位符，如 your_xxx_here）"""
        value = value.strip()
        if not value:
            return False
        lower = value.lower()
        return not any(hint in lower for hint in cls._PLACEHOLDER_HINTS)

    @classmethod
    def ensure_dirs(cls):
        cls.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        cls.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        (cls.BASE_DIR / "data").mkdir(parents=True, exist_ok=True)

    @classmethod
    def validate(cls):
        if not any(cls._is_valid_key(k) for k in (cls.AGENT_API_KEY, cls.ARK_API_KEY, cls.AGNES_API_KEY)):
            raise ValueError(
                "未配置任何 API Key，请在 .env 文件中配置以下任一:\n"
                "  AGENT_API_KEY (火山方舟 Agent Plan, 文生图/图生图/组图)\n"
                "  ARK_API_KEY (火山方舟标准 API, 可选: 图生图/组图升级 pro 模型)\n"
                "  AGNES_API_KEY (Agnes Image 2.1 Flash, 文生图/图生图)"
            )

    @classmethod
    def has_agnes(cls) -> bool:
        return cls._is_valid_key(cls.AGNES_API_KEY)

    @classmethod
    def get_api_key(cls, use_standard: bool = False) -> str:
        if use_standard:
            if cls._is_valid_key(cls.ARK_API_KEY):
                return cls.ARK_API_KEY
            return cls.AGENT_API_KEY
        return cls.AGENT_API_KEY or cls.ARK_API_KEY

    @classmethod
    def get_base_url(cls, use_standard: bool = False) -> str:
        if use_standard:
            return cls.ARK_STANDARD_BASE_URL
        return cls.ARK_BASE_URL

    @classmethod
    def has_standard_api(cls) -> bool:
        return cls._is_valid_key(cls.ARK_API_KEY)


config = Config()
config.ensure_dirs()
