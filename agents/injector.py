"""
Injector 💉 — 文本注入Agent (Extended)

注入策略：
1. Overlay（默认）：透明窗口叠加翻译文本
2. Font Replace：替换游戏字体为中文字体
3. Memory：WriteProcessMemory 直接写入

注入位置智能匹配：
- 跟随原文位置（Hooker 提供坐标）
- 字幕固定区域
- 对话固定区域
- 自由定位
"""

import asyncio, logging, time
from typing import Dict, Any, Set, Optional, List, Tuple
from core.agent_base import BabelAgent, AgentRole
from core.context_bus import ContextBus, BusEvent, TextSegment
from core.config import BabelConfig
from inject.engine import InjectEngine, InjectMode, OverlayRenderer, FontManager, TextOverlay

logger = logging.getLogger(__name__)

class InjectorAgent(BabelAgent):
    """文本注入Agent"""

    def __init__(self, config: BabelConfig, bus: ContextBus):
        super().__init__(AgentRole.INJECTOR, "Injector", config, bus)
        self._engine = InjectEngine(mode=InjectMode.OVERLAY)
        self._mode = InjectMode.OVERLAY
        self._font_mgr = FontManager()
        self._injected_count: int = 0

        # 位置策略
        self._pos_strategies = {
            "subtitle": lambda: (0, 750, 1920, 200),
            "dialog": lambda: (100, 550, 1720, 350),
            "menu": lambda: (200, 100, 1520, 880),
            "hud": lambda: (0, 0, 500, 200),
        }

    def interests(self) -> Set[BusEvent]:
        return {BusEvent.TRANSLATION_COMPLETE}

    async def process(self, segment: Optional[TextSegment], cycle_id: int) -> Dict:
        if not segment or not segment.translated_text:
            return {"injected": False}

        result = {"injected": False, "mode": self._mode.value}

        # 步骤1: 计算注入位置
        pos = self._calculate_position(segment)

        # 步骤2: 根据模式注入
        try:
            success = await self._engine.inject_text(
                segment.source_text, segment.translated_text,
                x=pos[0], y=pos[1], w=pos[2], h=pos[3],
                duration_ms=self._get_duration(segment.location)
            )
            result["injected"] = success
        except Exception as e:
            logger.error(f"Injection error: {e}")
            result["error"] = str(e)
            return result

        if result["injected"]:
            self._injected_count += 1
            self.metrics.texts_processed += 1

            # 发布注入事件
            await self.bus.publish(BusMessage(
                event=BusEvent.TEXT_INJECTED, source_agent="injector",
                text_segment=segment, cycle_id=cycle_id))

        return result

    def _calculate_position(self, segment: TextSegment) -> Tuple[int, int, int, int]:
        """计算注入位置"""
        location = segment.location or "general"
        strategy = self._pos_strategies.get(location, self._pos_strategies["subtitle"])
        return strategy()

    def _get_duration(self, location: str) -> int:
        """根据文本位置计算显示时长"""
        durations = {"menu": 10000, "dialog": 8000, "subtitle": 5000,
                      "hud": 3000, "quest": 8000}
        return durations.get(location, 5000)

    # ── 模式切换 ──────────────────────────────

    def set_mode(self, mode: str):
        try:
            self._mode = InjectMode(mode)
            self._engine.set_mode(self._mode)
        except ValueError:
            logger.warning(f"Invalid mode: {mode}")

    def toggle_overlay(self):
        """切换 Overlay 开关"""
        if self._mode == InjectMode.OVERLAY:
            if self._engine._overlay._running:
                self._engine.hide_overlay()
            else:
                self._engine.show_overlay()

    def clear_overlay(self):
        self._engine.clear_overlay()

    # ── 状态 ──────────────────────────────────

    def get_stats(self) -> Dict:
        return {"injected": self._injected_count, "mode": self._mode.value,
                "engine_stats": self._engine.get_stats()}
