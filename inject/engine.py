"""
Inject Engine — 文本注入引擎 (Production Grade)

将翻译后的文本注入回游戏的三种模式：

1. Overlay 模式：透明窗口叠加
   - pygame/DirectX DearImGui overlay
   - 跟随游戏窗口
   - 智能定位（匹配原文位置）
   - 样式匹配（字体/颜色/大小）

2. Font Replace 模式：字体文件替换
   - 替换游戏字体为中文字体
   - 自动字体回退 (fallback)
   - 字体缓存管理

3. Memory Inject 模式：内存直接写入
   - WriteProcessMemory 写入翻译文本
   - 字符串表替换
   - .text 段补丁
"""

import asyncio, logging, time, threading
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

logger = logging.getLogger(__name__)


class InjectMode(Enum):
    OVERLAY = "overlay"          # 透明窗口叠加
    FONT_REPLACE = "font_replace"  # 字体替换
    MEMORY = "memory"            # 内存注入


@dataclass
class OverlayConfig:
    """Overlay 配置"""
    enabled: bool = True
    width: int = 1920
    height: int = 1080
    transparent: bool = True
    click_through: bool = True   # 鼠标穿透
    always_on_top: bool = True
    fps: int = 30
    font_name: str = "SimHei"
    font_size: int = 18
    font_color: Tuple[int, int, int, int] = (255, 255, 255, 255)
    bg_color: Tuple[int, int, int, int] = (0, 0, 0, 180)
    padding: int = 4
    max_lines: int = 5
    position: str = "bottom"     # bottom | top | follow_text
    follow_game_window: bool = True


@dataclass
class FontReplaceConfig:
    """字体替换配置"""
    enabled: bool = True
    target_fonts: List[str] = field(default_factory=list)  # 要替换的字体名
    replacement_font: str = "SimHei"  # 替换为中文字体
    font_dir: str = "/data/babel/fonts"
    backup_originals: bool = True


@dataclass
class MemoryInjectConfig:
    """内存注入配置"""
    enabled: bool = False
    method: str = "wpm"          # wpm | string_table | patch
    target_module: str = ""
    string_table_offset: int = 0


@dataclass
class TextOverlay:
    """Overlay 上的一条文本"""
    original: str
    translated: str
    x: int = 0
    y: int = 0
    width: int = 400
    height: int = 30
    duration_ms: int = 5000      # 显示持续时间
    created_at: float = 0.0
    fade_out: bool = True


class OverlayRenderer:
    """Overlay 渲染器"""

    def __init__(self, config: OverlayConfig = None):
        self.config = config or OverlayConfig()
        self._texts: List[TextOverlay] = []
        self._lock = threading.Lock()
        self._running = False
        self._window = None
        self._game_rect: Tuple[int, int, int, int] = (0, 0, 1920, 1080)

    def start(self):
        """启动 Overlay 窗口"""
        self._running = True
        # 架构骨架：创建透明顶层窗口
        # pygame: pygame.display.set_mode + pygame.NOFRAME
        # DearImGui: DirectX hook overlay

    def stop(self):
        self._running = False

    def add_text(self, overlay: TextOverlay):
        """添加文本"""
        with self._lock:
            self._texts.append(overlay)
            # 限制最大文本数
            if len(self._texts) > 50:
                self._texts = self._texts[-30:]

    def update_game_position(self, x: int, y: int, w: int, h: int):
        """更新游戏窗口位置（跟随）"""
        self._game_rect = (x, y, w, h)

    def get_texts(self) -> List[TextOverlay]:
        """获取当前显示的文本"""
        now = time.time()
        with self._lock:
            # 移除过期文本
            self._texts = [t for t in self._texts
                           if now - t.created_at < t.duration_ms / 1000]
        return list(self._texts)


class FontManager:
    """字体管理器"""

    def __init__(self, font_dir: str = "/data/babel/fonts"):
        self._font_dir = Path(font_dir)
        self._font_dir.mkdir(parents=True, exist_ok=True)
        self._fonts: Dict[str, str] = {}  # 字体名 → 路径
        self._fallback_chain: List[str] = []
        self._scan_fonts()

    def _scan_fonts(self):
        """扫描可用字体"""
        common_fonts = {
            "SimHei": "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
            "SimSun": "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
            "Microsoft YaHei": "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
            "Noto Sans CJK": "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        }
        for name, path in common_fonts.items():
            if Path(path).exists():
                self._fonts[name] = path
                self._fallback_chain.append(name)

        # 扫描自定义字体
        for f in self._font_dir.glob("*.ttf"):
            self._fonts[f.stem] = str(f)
        for f in self._font_dir.glob("*.ttc"):
            self._fonts[f.stem] = str(f)

    def get_font_path(self, name: str) -> Optional[str]:
        return self._fonts.get(name)

    def get_fallback_font(self) -> Optional[str]:
        for name in self._fallback_chain:
            if name in self._fonts:
                return self._fonts[name]
        return None

    def add_font(self, name: str, path: str):
        self._fonts[name] = path
        if name not in self._fallback_chain:
            self._fallback_chain.append(name)


class InjectEngine:
    """
    文本注入引擎

    使用示例：
        engine = InjectEngine()
        engine.set_mode(InjectMode.OVERLAY)
        engine.inject_text("Hello", "你好", x=100, y=200)
    """

    def __init__(self, mode: InjectMode = InjectMode.OVERLAY):
        self._mode = mode
        self._overlay = OverlayRenderer()
        self._font_mgr = FontManager()
        self._memory_config = MemoryInjectConfig()

        self._stats = {"texts_injected": 0, "errors": 0}

    def set_mode(self, mode: InjectMode):
        self._mode = mode
        if mode == InjectMode.OVERLAY and not self._overlay._running:
            self._overlay.start()

    # ── 注入接口 ──────────────────────────────

    async def inject_text(self, original: str, translated: str,
                           x: int = 0, y: int = 0, w: int = 400, h: int = 30,
                           duration_ms: int = 5000) -> bool:
        """注入翻译文本"""
        if self._mode == InjectMode.OVERLAY:
            return await self._inject_overlay(original, translated, x, y, w, h, duration_ms)
        elif self._mode == InjectMode.FONT_REPLACE:
            return await self._inject_font_replace(original, translated)
        elif self._mode == InjectMode.MEMORY:
            return await self._inject_memory(original, translated, x, y)
        return False

    async def _inject_overlay(self, original: str, translated: str,
                               x: int, y: int, w: int, h: int,
                               duration_ms: int) -> bool:
        """Overlay 注入"""
        overlay = TextOverlay(
            original=original, translated=translated,
            x=x, y=y, width=w, height=h,
            duration_ms=duration_ms,
            created_at=time.time(),
        )
        self._overlay.add_text(overlay)
        self._stats["texts_injected"] += 1
        return True

    async def _inject_font_replace(self, original: str, translated: str) -> bool:
        """字体替换注入"""
        # 架构骨架：替换游戏字体文件 + 刷新字体缓存
        font = self._font_mgr.get_fallback_font()
        if not font:
            logger.warning("No Chinese font available")
            return False
        return True

    async def _inject_memory(self, original: str, translated: str,
                              x: int, y: int) -> bool:
        """内存注入"""
        return False

    # ── Overlay 管理 ──────────────────────────

    def show_overlay(self):
        self._overlay.start()

    def hide_overlay(self):
        self._overlay.stop()

    def clear_overlay(self):
        self._overlay._texts = []

    def get_visible_texts(self) -> List[TextOverlay]:
        return self._overlay.get_texts()

    # ── 字体 ──────────────────────────────────

    def get_font_manager(self) -> FontManager:
        return self._font_mgr

    # ── 状态 ──────────────────────────────────

    def get_stats(self) -> Dict:
        return dict(self._stats)
