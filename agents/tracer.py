"""
Tracer 🔍 — 文本追踪Agent

职责：跨帧追踪文本，避免重复翻译。
- 文本哈希指纹
- 帧间变化检测
- 新文本识别
- 重复文本过滤
"""

import asyncio, hashlib, logging, time
from typing import Dict, Any, Set, Optional, List
from core.agent_base import BabelAgent, AgentRole
from core.context_bus import ContextBus, BusEvent, TextSegment
from core.config import BabelConfig

logger = logging.getLogger(__name__)

class TracerAgent(BabelAgent):
    """文本追踪Agent"""

    def __init__(self, config: BabelConfig, bus: ContextBus):
        super().__init__(AgentRole.OCREYE, "Tracer", config, bus)
        self._seen_hashes: Dict[str, float] = {}  # hash → last_seen
        self._frame_texts: Dict[int, List[str]] = {}  # frame_id → [texts]
        self._ttl_seconds: float = 30.0

    def interests(self) -> Set[BusEvent]:
        return {BusEvent.TEXT_HOOKED, BusEvent.TEXT_OCR_D}

    async def process(self, segment: Optional[TextSegment], cycle_id: int) -> Dict:
        if not segment or not segment.source_text:
            return {"is_new": False}

        text_hash = hashlib.md5(segment.source_text.encode()).hexdigest()
        now = time.time()

        # 清理过期哈希
        self._seen_hashes = {h: t for h, t in self._seen_hashes.items()
                              if now - t < self._ttl_seconds}

        is_new = text_hash not in self._seen_hashes

        if is_new:
            self._seen_hashes[text_hash] = now
            if cycle_id not in self._frame_texts:
                self._frame_texts[cycle_id] = []
            self._frame_texts[cycle_id].append(segment.source_text)
            self.metrics.texts_processed += 1

        return {"is_new": is_new, "hash": text_hash[:8],
                "seen_count": len(self._seen_hashes)}

    def get_new_texts(self, frame_id: int) -> List[str]:
        return self._frame_texts.get(frame_id, [])

    def get_stats(self) -> Dict:
        return {"seen_hashes": len(self._seen_hashes),
                "frames_tracked": len(self._frame_texts)}
