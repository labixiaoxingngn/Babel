"""
BabelConfig — Babel 全局配置中心

控制 8 Agent 翻译流水线的所有参数。
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List


class PipelineState(Enum):
    """翻译流水线 12 状态机"""
    IDLE = "idle"
    HOOKING = "hooking"            # Hooker 注入中
    OCRING = "ocring"              # OCREye 提取中
    PARSING = "parsing"            # Parser 解析中
    LOOKUP = "lookup"              # Glossary 术语查询
    TRANSLATING = "translating"    # Translator 翻译中
    INJECTING = "injecting"        # Injector 注入中
    DUBBING = "dubbing"            # Dubber 配音中
    VERIFYING = "verifying"        # QualityGuard 校验
    CACHED = "cached"              # 缓存命中
    COMPLETED = "completed"
    ERROR = "error"


class LangPair(Enum):
    """语言对"""
    EN_ZH = ("en", "zh")           # 英→中
    JA_ZH = ("ja", "zh")           # 日→中
    KO_ZH = ("ko", "zh")           # 韩→中
    RU_ZH = ("ru", "zh")           # 俄→中
    FR_ZH = ("fr", "zh")           # 法→中
    DE_ZH = ("de", "zh")           # 德→中
    ES_ZH = ("es", "zh")           # 西→中
    ZH_EN = ("zh", "en")           # 中→英
    AUTO_ZH = ("auto", "zh")       # 自动检测→中

    @property
    def source(self) -> str: return self.value[0]
    @property
    def target(self) -> str: return self.value[1]


class GameGenre(Enum):
    """游戏类型（影响翻译策略）"""
    RPG = "rpg"
    ACTION = "action"
    FPS = "fps"
    STRATEGY = "strategy"
    HORROR = "horror"
    VISUAL_NOVEL = "visual_novel"
    SIMULATION = "simulation"
    UNKNOWN = "unknown"


@dataclass
class BabelConfig:
    """Babel 全局配置"""

    # ── 语言 ──
    lang_pair: LangPair = LangPair.AUTO_ZH
    game_genre: GameGenre = GameGenre.UNKNOWN

    # ── Hook 配置 ──
    hook_method: str = "auto"          # auto | dll_inject | overlay | ocr_only
    hook_target: str = ""              # 目标进程名或窗口标题
    enable_font_replacement: bool = True  # 字体替换（中文字体注入）
    enable_overlay: bool = True        # Overlay 叠加层

    # ── OCR 配置 ──
    ocr_enabled: bool = True           # OCR 作为后备/验证
    ocr_engine: str = "easyocr"        # easyocr | tesseract | vision_ai
    ocr_languages: List[str] = field(default_factory=lambda: ["en", "ch_sim", "ja"])
    ocr_interval_ms: int = 500         # OCR 扫描间隔

    # ── 翻译模型 ──
    translation_models: List[str] = field(default_factory=lambda: [
        "deepseek-v4-pro",             # 主翻译（深度推理）
        "claude-sonnet-4",             # 备用翻译（文学质量）
        "gemini-2.5-flash",            # 快速翻译（菜单/UI）
        "mimo-v2.5",                   # MiMo翻译
    ])
    translation_strategy: str = "parallel_vote"  # parallel_vote | cascade | fastest
    max_translation_tokens: int = 2048

    # ── TTS 配置 ──
    tts_enabled: bool = True
    tts_model: str = "mimo-tts-v2.5"
    tts_voice: str = "female_zh"
    tts_speed: float = 1.0
    tts_emotion: str = "auto"          # auto | neutral | excited | serious

    # ── 术语库 ──
    glossary_enabled: bool = True
    glossary_backend: str = "chromadb"
    glossary_dir: str = "/data/babel/glossary/store"
    glossary_auto_learn: bool = True    # 自动学习新术语

    # ── 缓存 ──
    cache_enabled: bool = True
    cache_backend: str = "redis"        # redis | memory | json
    cache_ttl_seconds: int = 3600
    max_cache_entries: int = 50000

    # ── 输出 ──
    output_dir: str = "/data/babel/output"
    enable_metrics: bool = True
    log_level: str = "INFO"

    # ── 超时 ──
    hook_timeout_s: float = 10.0
    ocr_timeout_s: float = 5.0
    translation_timeout_s: float = 8.0
    injection_timeout_s: float = 3.0
    tts_timeout_s: float = 5.0
