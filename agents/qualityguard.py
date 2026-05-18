"""
QualityGuard 🛡 — 翻译质量守护Agent

职责：校验翻译质量，阻止低质量译文注入。
- 完整性检查
- 术语一致性检查
- 语境适配检查
- 回译验证
"""

import asyncio, logging
from typing import Dict, Any, Set, Optional
from core.agent_base import BabelAgent, AgentRole
from core.context_bus import ContextBus, BusEvent, TextSegment
from core.config import BabelConfig
from tools.quality_checker import QualityChecker, QualityReport

logger = logging.getLogger(__name__)

class QualityGuardAgent(BabelAgent):
    """翻译质量守护Agent"""

    def __init__(self, config: BabelConfig, bus: ContextBus):
        super().__init__(AgentRole.INJECTOR, "QualityGuard", config, bus)
        self._checker = QualityChecker()
        self._min_score = 0.6
        self._rejections: int = 0

    def interests(self) -> Set[BusEvent]:
        return {BusEvent.TRANSLATION_COMPLETE}

    async def process(self, segment: Optional[TextSegment], cycle_id: int) -> Dict:
        if not segment or not segment.translated_text:
            return {"passed": False, "reason": "no_translation"}

        report = self._checker.check(
            segment.source_text, segment.translated_text,
            context=segment.game_state, location=segment.location
        )

        passed = report.score >= self._min_score

        if not passed:
            self._rejections += 1
            logger.warning(f"Quality rejected: score={report.score:.2f}, "
                           f"issues={report.issues}")
            return {"passed": False, "score": report.score, "issues": report.issues,
                    "suggestions": report.suggestions}

        return {"passed": True, "score": report.score, "token_estimate": 30000}

    def set_min_score(self, score: float):
        self._min_score = score

    def get_stats(self) -> Dict:
        return {"rejections": self._rejections, "min_score": self._min_score}
