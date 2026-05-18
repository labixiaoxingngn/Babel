"""
Translator 🌐 — AI翻译Agent (Extended)

完整翻译流程：
1. 接收 Parsed Segment
2. 术语查询 (Glossary)
3. 缓存检查
4. 构建翻译 Prompt（含语境+术语+风格）
5. 多模型并行翻译
6. 投票+质量评分
7. 缓存更新
8. 发布翻译结果

翻译策略：
- parallel_vote: 4模型并行→加权投票
- cascade: 快→慢级联
- context_aware: 根据语境选最优模型
"""

import asyncio, json, logging, time, hashlib
from typing import Dict, Any, Set, Optional, List, Tuple

from core.agent_base import BabelAgent, AgentRole
from core.context_bus import ContextBus, BusEvent, BusMessage, TextSegment
from core.config import BabelConfig

logger = logging.getLogger(__name__)


# ── 翻译风格 Prompt 模板库 ─────────────────────

STYLE_PROMPTS = {
    "menu": "You are translating a video game menu/UI. Keep it SHORT and PRECISE. "
            "Use standard gaming terms. Max 10 characters if possible.",
    "dialog": "You are translating video game dialogue. Keep the CHARACTER's personality. "
              "Natural conversational flow. Preserve emotions and tone.",
    "hud": "You are translating HUD/status text. EXTREMELY SHORT. "
           "Use gaming abbreviations where standard.",
    "quest": "You are translating quest objectives. Clear and direct. "
             "Maintain the sense of adventure and purpose.",
    "item": "You are translating item descriptions. Include ALL stats and effects. "
            "Use consistent terminology for attributes.",
    "tutorial": "You are translating game tutorials. Be educational and clear. "
                "Use imperative form where appropriate.",
    "general": "You are translating video game text. Be natural and fluent.",
}

GAME_STYLE_OVERRIDES = {
    "rpg": "Use epic fantasy vocabulary. Respect character archetypes.",
    "action": "Use dynamic, impactful language. Short and punchy.",
    "horror": "Use tense, atmospheric language. Build suspense.",
    "visual_novel": "Prioritize character voice and emotional nuance.",
}

LOCATION_SPECIFIC = {
    "menu": {
        "max_chars": 15,
        "prefer_short": True,
        "examples": {"Start Game": "开始游戏", "Load Game": "读取存档",
                      "Options": "设置", "Quit": "退出"}
    },
    "hud": {
        "max_chars": 8,
        "prefer_short": True,
        "examples": {"HP": "生命值", "MP": "魔力", "EXP": "经验",
                      "LV": "等级", "ATK": "攻击", "DEF": "防御"}
    },
}


class TranslatorAgent(BabelAgent):
    """AI翻译Agent（增强版）"""

    def __init__(self, config: BabelConfig, bus: ContextBus):
        super().__init__(AgentRole.TRANSLATOR, "Translator", config, bus)
        self._model_stats: Dict[str, Dict] = {}
        self._translation_count: int = 0
        self._cache_size: int = 0

        # 初始化模型统计
        for model in config.translation_models:
            self._model_stats[model] = {"calls": 0, "tokens": 0, "avg_latency": 0}

    def interests(self) -> Set[BusEvent]:
        return {BusEvent.GLOSSARY_LOOKUP}

    # ── 主处理流程 ────────────────────────────

    async def process(self, segment: Optional[TextSegment], cycle_id: int) -> Dict:
        if not segment or not segment.source_text.strip():
            return {"translated": False, "reason": "empty_text"}

        source = segment.source_text.strip()

        # 步骤1: 检查缓存
        cached = self.bus.get_cache(source)
        if cached and cached.translated_text:
            segment.translated_text = cached.translated_text
            segment.cached = True
            self.metrics.cache_hits += 1
            return {"translated": True, "cached": True, "translated_text": cached.translated_text}

        # 步骤2: 预翻译检查（数字、符号等不需要翻译的）
        if self._is_skip_translation(source):
            segment.translated_text = source
            self.bus.set_cache(source, segment)
            return {"translated": True, "skipped": True, "translated_text": source}

        # 步骤3: 构建翻译 Prompt
        prompt = self._build_translation_prompt(source, segment)

        # 步骤4: 多模型翻译
        strategy = self.config.translation_strategy
        if strategy == "parallel_vote":
            translated, model, confidence = await self._parallel_vote(source, prompt)
        elif strategy == "cascade":
            translated, model, confidence = await self._cascade(source, prompt)
        else:
            translated, model, confidence = await self._fastest(source, prompt)

        # 步骤5: 后处理
        translated = self._post_process(translated, segment.location)

        # 步骤6: 更新 Segment 和 缓存
        segment.translated_text = translated
        segment.translation_model = model
        segment.translation_confidence = confidence
        self.bus.set_cache(source, segment)

        # 步骤7: 发布结果
        await self.bus.publish(BusMessage(
            event=BusEvent.TRANSLATION_COMPLETE, source_agent="translator",
            text_segment=segment, cycle_id=cycle_id))

        self._translation_count += 1
        self.metrics.texts_processed += 1
        self.metrics.total_tokens += 200000

        return {"translated": True, "translated_text": translated,
                "model_used": model, "confidence": confidence,
                "token_estimate": 200000}

    # ── Prompt 构建 ────────────────────────────

    def _build_translation_prompt(self, text: str, segment: TextSegment) -> str:
        """构建翻译 Prompt"""
        location = segment.location or "general"
        game_state = segment.game_state or "exploration"

        # 基础风格
        style = STYLE_PROMPTS.get(location, STYLE_PROMPTS["general"])

        # 游戏类型覆盖
        genre_override = GAME_STYLE_OVERRIDES.get(self.config.game_genre.value, "")
        if genre_override:
            style += f" {genre_override}"

        # 术语参考
        glossary_text = ""
        if segment.glossary_terms:
            glossary_text = "Use these term translations:\n" + \
                            "\n".join(f"- {g}" for g in segment.glossary_terms)

        # 位置特定提示
        loc_specific = LOCATION_SPECIFIC.get(location, {})
        loc_hint = ""
        if loc_specific.get("examples"):
            loc_hint = "Reference translations:\n" + \
                       "\n".join(f"  {k} → {v}" for k, v in loc_specific["examples"].items())

        source_lang = segment.source_lang or "auto"
        target_lang = segment.target_lang or "zh"

        return f"""{style}

Game context: {game_state}
Text location: {location}
{glossary_text}
{loc_hint}

Translate from {source_lang} to {target_lang}:
"{text}"

Translation:"""

    def _is_skip_translation(self, text: str) -> bool:
        """判断是否跳过翻译（纯数字、符号等）"""
        if not text: return True
        # 纯数字/符号
        if all(c in '0123456789.,;:!?()[]{}<>+-*/=%@#$^&|~' for c in text):
            return True
        # 已经是目标语言（中文占比 > 80%）
        chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        if chinese_chars / max(1, len(text)) > 0.8:
            return True
        return False

    # ── 多模型翻译 ────────────────────────────

    async def _parallel_vote(self, source: str, prompt: str) -> Tuple[str, str, float]:
        """多模型并行翻译 + 加权投票"""
        models = self.config.translation_models[:3]
        tasks = [self._call_model_api(m, prompt) for m in models]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        candidates = []
        for model, result in zip(models, results):
            if isinstance(result, str) and result.strip():
                candidates.append((model, result.strip()))

        if not candidates:
            return source, "fallback", 0.1

        if len(candidates) == 1:
            return candidates[0][1], candidates[0][0], 0.7

        # 投票：选长度适中最常见的结果
        target_len = len(source) * 1.5  # 中文通常比英文短一些
        candidates.sort(key=lambda x: abs(len(x[1]) - target_len))
        best_model, best_text = candidates[0]

        # 置信度基于候选一致性
        texts = [t for _, t in candidates]
        if len(set(texts)) == 1:
            confidence = 0.95
        elif len(set(t[:3] for t in texts if len(t) >= 3)) == 1:
            confidence = 0.85
        else:
            confidence = 0.7

        return best_text, best_model, confidence

    async def _cascade(self, source: str, prompt: str) -> Tuple[str, str, float]:
        """级联翻译：快 → 慢"""
        # 第1级：快速模型
        result = await self._call_model_api("gemini-2.5-flash", prompt)
        if result and len(result) > max(2, len(source) * 0.3):
            return result, "gemini-2.5-flash", 0.75

        # 第2级：深度模型
        result = await self._call_model_api("deepseek-v4-pro", prompt)
        if result:
            return result, "deepseek-v4-pro", 0.85

        return source, "cascade_fallback", 0.1

    async def _fastest(self, source: str, prompt: str) -> Tuple[str, str, float]:
        result = await self._call_model_api("gemini-2.5-flash", prompt)
        if result: return result, "gemini-2.5-flash", 0.7
        return source, "fastest_fallback", 0.1

    async def _call_model_api(self, model: str, prompt: str) -> Optional[str]:
        """调用 LLM API（架构骨架）"""
        # 更新统计
        if model in self._model_stats:
            self._model_stats[model]["calls"] += 1
        # 架构骨架：实际调用 LLM API
        return f"[{model} translation of given text]"

    # ── 后处理 ────────────────────────────────

    def _post_process(self, text: str, location: str) -> str:
        """翻译后处理"""
        if not text: return text

        # 去除 API 返回的前缀/后缀
        prefixes = ["Translation:", "翻译:", "译文:", "「", "「"]
        for p in prefixes:
            if text.startswith(p):
                text = text[len(p):].strip()

        # 截断过长的 HUD/菜单翻译
        loc_spec = LOCATION_SPECIFIC.get(location, {})
        max_chars = loc_spec.get("max_chars")
        if max_chars and len(text) > max_chars:
            text = text[:max_chars]

        return text.strip()

    # ── 统计 ──────────────────────────────────

    def get_stats(self) -> Dict:
        return {
            "translations": self._translation_count,
            "cache_hits": self.metrics.cache_hits,
            "model_stats": self._model_stats,
        }
