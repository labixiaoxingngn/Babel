"""
Parser 📝 — 文本解析与语境标注Agent

职责：解析捕获的文本，标注语境信息。
- 文本位置识别（菜单/对话/字幕/HUD/物品描述）
- 游戏状态标注（战斗中/探索中/菜单中）
- 格式解析（转义字符·颜色代码·变量替换）
- 文本规范化（去除冗余标记）
"""

import asyncio, logging, re
from typing import Dict, Any, Set, Optional, List
from core.agent_base import BabelAgent, AgentRole
from core.context_bus import ContextBus, BusEvent, TextSegment
from core.config import BabelConfig

logger = logging.getLogger(__name__)

class ParserAgent(BabelAgent):
    """文本解析Agent"""

    # 位置关键词
    MENU_KW = ["start","option","setting","save","load","quit","开始","选项","设置","存档"]
    DIALOG_KW = ["「","」","\"","\"",":","：","……","——"]
    QUEST_KW = ["quest","mission","objective","任务","目标"]
    COMBAT_KW = ["damage","attack","defense","hp","mp","伤害","攻击","防御"]

    def __init__(self, config: BabelConfig, bus: ContextBus):
        super().__init__(AgentRole.PARSER, "Parser", config, bus)

    def interests(self) -> Set[BusEvent]:
        return {BusEvent.TEXT_HOOKED, BusEvent.TEXT_OCR_D}

    async def process(self, segment: Optional[TextSegment], cycle_id: int) -> Dict:
        if not segment:
            return {"parsed": False, "reason": "no_segment"}

        segment.location = self._classify_location(segment.source_text)
        segment.game_state = self._classify_game_state(segment.source_text)
        segment.source_text = self._normalize(segment.source_text)
        segment.context = f"location={segment.location},state={segment.game_state}"

        await self.bus.publish(BusMessage(
            event=BusEvent.TEXT_PARSED, source_agent="parser",
            text_segment=segment, cycle_id=cycle_id))

        return {"parsed": True, "location": segment.location,
                "game_state": segment.game_state}

    def _classify_location(self, text: str) -> str:
        t = text.lower()
        if any(kw in t for kw in self.MENU_KW): return "menu"
        if any(kw in t for kw in self.QUEST_KW): return "quest"
        if any(kw in t for kw in self.COMBAT_KW): return "hud"
        if any(c in text for c in self.DIALOG_KW): return "dialog"
        if len(text) < 15 and any(c.isdigit() for c in text): return "hud"
        if len(text) > 50: return "dialog"
        return "general"

    def _classify_game_state(self, text: str) -> str:
        t = text.lower()
        if any(kw in t for kw in ["attack","damage","enemy","敌人","攻击"]):
            return "combat"
        if any(kw in t for kw in ["save","load","option","menu","存档"]):
            return "menu"
        if len(text) > 40: return "dialog"
        return "exploration"

    def _normalize(self, text: str) -> str:
        text = re.sub(r'<[^>]+>', '', text)
        text = re.sub(r'\{[^}]+\}', '', text)
        text = re.sub(r'\[color=[^\]]+\]', '', text)
        text = re.sub(r'\\n|\\r|\\t', ' ', text)
        return ' '.join(text.split())
