"""
Dubber 🎙 — 语音配音Agent (Extended)

完整配音流程：
1. 接收翻译完成的文本
2. 判断是否需要配音（跳过菜单/HUD）
3. 选择语音配置（角色/情感/语速）
4. 缓存检查
5. TTS 合成
6. 音频播放（可选）
7. 缓存更新
"""

import asyncio, hashlib, logging, time
from typing import Dict, Any, Set, Optional, Tuple
from pathlib import Path
from core.agent_base import BabelAgent, AgentRole
from core.context_bus import ContextBus, BusEvent, BusMessage, TextSegment
from core.config import BabelConfig
from tts.engine import TTSEngine, TTSBackend

logger = logging.getLogger(__name__)

class DubberAgent(BabelAgent):
    """语音配音Agent"""

    def __init__(self, config: BabelConfig, bus: ContextBus):
        super().__init__(AgentRole.DUBBER, "Dubber", config, bus)
        self._engine = TTSEngine(output_dir="/data/babel/output/dub")
        self._cache: Dict[str, str] = {}
        self._output_dir = Path("/data/babel/output/dub")
        self._output_dir.mkdir(parents=True, exist_ok=True)

        # 声音库 (角色 → 声音配置)
        self._voice_profiles = {
            "hero_male": {"voice": "narrator_male", "speed": 1.05, "emotion": "confident"},
            "heroine_female": {"voice": "narrator_female", "speed": 1.0, "emotion": "lively"},
            "elder": {"voice": "narrator_male", "speed": 0.85, "emotion": "calm"},
            "child": {"voice": "narrator_female", "speed": 1.15, "emotion": "cheerful"},
            "villain": {"voice": "narrator_male", "speed": 0.9, "emotion": "serious"},
            "narrator": {"voice": "narrator_male", "speed": 1.0, "emotion": "neutral"},
            "monster": {"voice": "narrator_male", "speed": 0.75, "emotion": "angry"},
            "default": {"voice": "narrator_female", "speed": 1.0, "emotion": "neutral"},
        }

        # 游戏状态 → 默认情绪
        self._state_emotions = {
            "combat": "excited", "danger": "urgent", "exploration": "neutral",
            "dialog": "neutral", "cutscene": "serious", "victory": "excited",
        }

        # 配音策略
        self._dub_rules = {
            "menu": False, "hud": False, "item": False,
            "dialog": True, "subtitle": True, "quest": True,
            "tutorial": True, "general": False,
        }

    def interests(self) -> Set[BusEvent]:
        return {BusEvent.TRANSLATION_COMPLETE}

    async def process(self, segment: Optional[TextSegment], cycle_id: int) -> Dict:
        if not segment or not segment.translated_text:
            return {"dubbed": False, "reason": "no_text"}

        if not self._should_dub(segment):
            return {"dubbed": False, "reason": "rule_skip"}

        text = segment.translated_text

        # 步骤1: 缓存检查
        cache_key = hashlib.md5(f"{text}:{segment.location}:{segment.game_state}".encode()).hexdigest()
        if cache_key in self._cache:
            self.metrics.cache_hits += 1
            return {"dubbed": True, "cached": True, "audio_path": self._cache[cache_key]}

        # 步骤2: 选择声音配置
        voice, speed, emotion = self._select_voice(segment)

        # 步骤3: TTS 合成
        try:
            audio_path = await self._engine.synthesize(text, voice=voice, speed=speed, emotion=emotion)
        except Exception as e:
            logger.error(f"TTS error: {e}")
            return {"dubbed": False, "reason": str(e)}

        if audio_path:
            self._cache[cache_key] = audio_path
            self.metrics.texts_processed += 1
            self.metrics.total_tokens += 80000

            await self.bus.publish(BusMessage(
                event=BusEvent.TTS_COMPLETE, source_agent="dubber",
                data={"audio_path": audio_path, "text": text},
                cycle_id=cycle_id))

            return {"dubbed": True, "audio_path": audio_path, "token_estimate": 80000}

        return {"dubbed": False, "reason": "synthesis_failed"}

    def _should_dub(self, segment: TextSegment) -> bool:
        """判断是否需要配音"""
        if not self.config.tts_enabled:
            return False

        location = segment.location or "general"
        should = self._dub_rules.get(location, False)

        # 文本长度检查
        if len(segment.translated_text) < 3:
            return False
        if len(segment.translated_text) > 500:
            return False  # 太长的文本可能是描述性文字

        return should

    def _select_voice(self, segment: TextSegment) -> Tuple[str, float, str]:
        """选择声音配置"""
        state = segment.game_state or "exploration"

        # 根据游戏状态选择情绪
        emotion = self._state_emotions.get(state, "neutral")

        # 根据文本位置选择角色
        location = segment.location or "general"
        if location in ("dialog", "subtitle"):
            profile = self._voice_profiles["default"]
        elif location == "quest":
            profile = self._voice_profiles["narrator"]
        else:
            profile = self._voice_profiles["default"]

        return profile["voice"], profile["speed"], emotion

    # ── 声音管理 ──────────────────────────────

    def set_voice_profile(self, name: str, voice: str, speed: float, emotion: str):
        self._voice_profiles[name] = {"voice": voice, "speed": speed, "emotion": emotion}

    def set_dub_rule(self, location: str, should_dub: bool):
        self._dub_rules[location] = should_dub

    def get_stats(self) -> Dict:
        return {"cached_dubs": len(self._cache), "voice_profiles": len(self._voice_profiles),
                "dub_rules": self._dub_rules}
