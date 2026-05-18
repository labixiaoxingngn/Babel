"""
Hooker 🪝 — 文本钩子Agent (Extended)

完整文本捕获流程：
1. 附加到目标游戏进程
2. 注入 Hook DLL
3. 安装文本渲染 Hook 点
4. 拦截文本 → TextBuffer
5. 定期 flush 到 ContextBus
6. 帧同步
"""

import asyncio, logging, time
from typing import Dict, Any, Set, Optional, List
from core.agent_base import BabelAgent, AgentRole
from core.context_bus import ContextBus, BusEvent, BusMessage, TextSegment
from core.config import BabelConfig
from hook.engine import HookEngine, HookMethod
from tools.language_detector import LanguageDetector
from tools.game_db import GameDatabase

logger = logging.getLogger(__name__)

class HookerAgent(BabelAgent):
    """文本钩子Agent"""

    def __init__(self, config: BabelConfig, bus: ContextBus):
        super().__init__(AgentRole.HOOKER, "Hooker", config, bus)
        self._engine = HookEngine()
        self._game_db = GameDatabase()
        self._injected = False
        self._process_found = False
        self._flush_interval = 0.2  # 200ms
        self._last_flush = 0.0
        self._captured_texts: List[str] = []
        self._text_buffer: Dict[str, float] = {}  # text → first_seen (去重)

    def interests(self) -> Set[BusEvent]:
        return {BusEvent.PIPELINE_START}

    async def process(self, segment: Optional[TextSegment], cycle_id: int) -> Dict:
        result = {"texts_captured": 0, "hook_active": self._injected}

        # 步骤1: 查找并注入进程
        if not self._injected:
            success = await self._attach_to_game()
            if not success:
                result["fallback"] = "ocr"
                return result

        # 步骤2: 获取拦截的文本
        texts = await self._get_texts()
        if not texts:
            return result

        # 步骤3: 去重 + 语言检测
        new_texts = self._deduplicate(texts)

        # 步骤4: 发布到总线
        for text in new_texts:
            lang = LanguageDetector.detect(text)
            await self.bus.publish(BusMessage(
                event=BusEvent.TEXT_HOOKED, source_agent="hooker",
                text_segment=TextSegment(
                    source_text=text, capture_method="hook",
                    source_lang=lang.value if lang else "auto",
                    target_lang=self.config.lang_pair.target,
                    timestamp=time.time(), cycle_id=cycle_id),
                cycle_id=cycle_id))

        result["texts_captured"] = len(new_texts)
        self.metrics.texts_processed += len(new_texts)
        return result

    async def _attach_to_game(self) -> bool:
        """附加到游戏进程"""
        target = self.config.hook_target

        # 查找进程
        proc = self._engine.find_process(window_title=target)
        if not proc:
            proc = self._engine.find_process(process_name=target)
        if not proc:
            logger.debug(f"Waiting for process: {target}")
            return False

        self._process_found = True

        # 查询游戏数据库
        game_data = self._game_db.get_game(target)
        if game_data:
            known = game_data.get("known", {})
            logger.info(f"Known game: {known.get('engine', 'unknown')}")

        # 安装 Hook
        installed = self._engine.install_all()
        if installed > 0:
            self._injected = True
            self._engine.start_intercept()
            logger.info(f"Hooks installed: {installed}")
            return True

        return False

    async def _get_texts(self) -> List[str]:
        """获取拦截到的文本"""
        texts = self._engine.get_intercepted_texts(flush=True, deduplicate=False)
        self._captured_texts.extend(texts)
        # 限制缓冲区
        if len(self._captured_texts) > 200:
            self._captured_texts = self._captured_texts[-100:]
        return texts

    def _deduplicate(self, texts: List[str]) -> List[str]:
        """去除短时间内重复的文本"""
        now = time.time()
        new_texts = []

        # 清理过期条目
        self._text_buffer = {t: ts for t, ts in self._text_buffer.items()
                              if now - ts < 30.0}

        for text in texts:
            text = text.strip()
            if not text or len(text) < 2:
                continue
            if text not in self._text_buffer:
                self._text_buffer[text] = now
                new_texts.append(text)

        return new_texts

    def get_stats(self) -> Dict:
        return {"injected": self._injected, "process_found": self._process_found,
                "engine_stats": self._engine.get_stats(),
                "texts_captured": len(self._captured_texts)}
