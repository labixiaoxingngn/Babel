"""
ContextBus — Babel 翻译上下文总线

发布/订阅模型，8 Agent 通过此总线交换文本片段、翻译结果、术语引用。
每个文本片段从 Hook/OCR 捕获到翻译注入的完整生命周期在总线上流转。
"""

import asyncio
import time
import logging
from typing import Dict, List, Any, Callable, Optional
from dataclasses import dataclass, field
from collections import defaultdict
from enum import Enum

logger = logging.getLogger(__name__)


class BusEvent(Enum):
    """翻译总线事件"""
    # 文本捕获
    TEXT_HOOKED = "text_hooked"              # Hooker: 捕获原始文本
    TEXT_OCR_D = "text_ocr_d"                # OCREye: OCR 提取文本
    TEXT_MERGED = "text_merged"              # 文本合并（Hook + OCR 去重）

    # 解析
    TEXT_PARSED = "text_parsed"              # Parser: 解析完成
    CONTEXT_ANNOTATED = "context_annotated"  # 语境标注完成

    # 术语
    GLOSSARY_LOOKUP = "glossary_lookup"       # 术语查询
    GLOSSARY_HIT = "glossary_hit"            # 术语命中
    GLOSSARY_LEARNED = "glossary_learned"     # 新术语学习

    # 翻译
    TRANSLATION_REQUESTED = "translation_requested"
    TRANSLATION_COMPLETE = "translation_complete"
    TRANSLATION_VOTE = "translation_vote"     # 多模型投票

    # 注入
    TEXT_INJECTED = "text_injected"           # Injector: 注入完成
    OVERLAY_UPDATED = "overlay_updated"       # Overlay 更新

    # 配音
    TTS_REQUESTED = "tts_requested"
    TTS_COMPLETE = "tts_complete"

    # 控制
    PIPELINE_START = "pipeline_start"
    PIPELINE_END = "pipeline_end"
    STATE_CHANGED = "state_changed"
    ERROR_OCCURRED = "error"


@dataclass
class TextSegment:
    """文本片段（翻译的基本单元）"""
    id: str = ""
    source_text: str = ""                    # 原文
    translated_text: str = ""                # 译文
    source_lang: str = "auto"
    target_lang: str = "zh"

    # 上下文
    context: str = ""                        # 语境描述
    location: str = ""                       # 位置：menu/dialog/subtitle/hud/item/quest
    game_state: str = ""                     # 游戏状态：combat/exploration/menu/dialog

    # 元数据
    capture_method: str = ""                 # hook | ocr
    confidence: float = 0.0
    timestamp: float = 0.0
    cycle_id: int = 0

    # 翻译元数据
    translation_model: str = ""
    translation_confidence: float = 0.0
    glossary_terms: List[str] = field(default_factory=list)
    cached: bool = False


@dataclass
class BusMessage:
    """总线消息"""
    event: BusEvent
    source_agent: str
    data: Dict[str, Any] = field(default_factory=dict)
    text_segment: Optional[TextSegment] = None
    timestamp: float = field(default_factory=time.time)
    cycle_id: int = 0


class ContextBus:
    """翻译上下文总线"""

    def __init__(self, max_history: int = 10000):
        self._subscribers: Dict[BusEvent, List[Callable]] = defaultdict(list)
        self._history: List[BusMessage] = []
        self._max_history = max_history
        self._latest: Dict[BusEvent, BusMessage] = {}
        self._cycle_segments: Dict[int, List[TextSegment]] = defaultdict(list)
        self._translation_cache: Dict[str, TextSegment] = {}  # source_text → translated
        self._lock: Optional[asyncio.Lock] = None

    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    def subscribe(self, event_type: BusEvent, callback: Callable):
        if callback not in self._subscribers[event_type]:
            self._subscribers[event_type].append(callback)

    async def publish(self, msg: BusMessage):
        async with self._get_lock():
            self._history.append(msg)
            self._latest[msg.event] = msg
            if msg.text_segment:
                self._cycle_segments[msg.cycle_id].append(msg.text_segment)
            if len(self._history) > self._max_history:
                self._history = self._history[-self._max_history:]

        tasks = []
        for cb in self._subscribers.get(msg.event, []):
            if asyncio.iscoroutinefunction(cb):
                tasks.append(asyncio.create_task(cb(msg)))
            else:
                try: cb(msg)
                except Exception as e: logger.error(f"Callback error: {e}")
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    def get_latest(self, event: BusEvent) -> Optional[BusMessage]:
        return self._latest.get(event)

    def get_cycle_segments(self, cycle_id: int) -> List[TextSegment]:
        return list(self._cycle_segments.get(cycle_id, []))

    def get_cache(self, source_text: str) -> Optional[TextSegment]:
        return self._translation_cache.get(source_text)

    def set_cache(self, source_text: str, segment: TextSegment):
        self._translation_cache[source_text] = segment
        if len(self._translation_cache) > 50000:
            # 移除最旧的 1000 条
            keys = list(self._translation_cache.keys())[:1000]
            for k in keys:
                del self._translation_cache[k]

    def clear_cycle(self, cycle_id: int):
        self._cycle_segments.pop(cycle_id, None)

    def get_stats(self) -> Dict[str, Any]:
        return {
            "history_count": len(self._history),
            "cache_size": len(self._translation_cache),
            "active_cycles": len(self._cycle_segments),
        }
