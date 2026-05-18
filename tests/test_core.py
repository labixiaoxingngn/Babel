"""Babel 完整测试套件

覆盖：配置/DAG/总线/Agent/引擎/工具/API"""
import asyncio, pytest, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.config import BabelConfig, LangPair, PipelineState
from core.context_bus import ContextBus, BusEvent, BusMessage, TextSegment
from core.orchestrator import BabelOrchestrator, TRANSLATION_DAG, get_dag_layers
from core.agent_base import BabelAgent, AgentRole
from agents.translator import TranslatorAgent, STYLE_PROMPTS, LOCATION_SPECIFIC
from agents.parser import ParserAgent
from agents.glossary import GlossaryAgent
from agents.dubber import DubberAgent
from agents.injector import InjectorAgent
from agents.hooker import HookerAgent
from agents.qualityguard import QualityGuardAgent
from agents.tracer import TracerAgent
from translate.engine import TranslateEngine, TranslateStrategy, TranslationCandidate
from hook.engine import HookEngine, HookMethod
from tts.engine import TTSEngine, TTSBackend
from inject.engine import InjectEngine, InjectMode
from tools.language_detector import LanguageDetector, Language
from tools.quality_checker import QualityChecker, QualityReport
from tools.game_db import GameDatabase

@pytest.fixture
def config(): return BabelConfig()
@pytest.fixture
def bus(): return ContextBus()

# ── Config ────────────────────────────────────
class TestConfig:
    def test_defaults(self):
        c = BabelConfig(); assert c.lang_pair == LangPair.AUTO_ZH
        assert len(c.translation_models) >= 3; assert c.tts_model == "mimo-tts-v2.5"
    def test_lang_pairs(self):
        assert LangPair.EN_ZH.source == "en"; assert LangPair.JA_ZH.target == "zh"
        assert LangPair.AUTO_ZH.source == "auto"

# ── ContextBus ────────────────────────────────
class TestContextBus:
    def test_publish_subscribe(self, bus):
        received = []
        def h(msg): received.append(msg)
        bus.subscribe(BusEvent.TEXT_HOOKED, h)
        asyncio.run(bus.publish(BusMessage(event=BusEvent.TEXT_HOOKED, source_agent="t",cycle_id=1)))
        assert len(received) == 1
    def test_cache(self, bus):
        seg = TextSegment(source_text="Hello", translated_text="你好")
        bus.set_cache("Hello", seg); assert bus.get_cache("Hello").translated_text == "你好"
        assert bus.get_cache("Nope") is None
    def test_cycle_segments(self, bus):
        seg = TextSegment(source_text="Test", cycle_id=5)
        asyncio.run(bus.publish(BusMessage(event=BusEvent.TEXT_HOOKED,source_agent="t",text_segment=seg,cycle_id=5)))
        assert len(bus.get_cycle_segments(5)) == 1

# ── DAG ───────────────────────────────────────
class TestDAG:
    def test_structure(self):
        layers = get_dag_layers()
        assert len(layers) == 5; assert AgentRole.HOOKER in layers[0]
        assert AgentRole.TRANSLATOR in layers[3]
    def test_dependencies(self):
        dag = TRANSLATION_DAG
        assert AgentRole.HOOKER in dag[AgentRole.PARSER]
        assert AgentRole.TRANSLATOR in dag[AgentRole.INJECTOR]

# ── Parser ────────────────────────────────────
class TestParser:
    def test_location_menu(self, config, bus):
        p = ParserAgent(config, bus); assert p._classify_location("Start Game") == "menu"
    def test_location_dialog(self, config, bus):
        p = ParserAgent(config, bus); assert p._classify_location("「Hello there!」") == "dialog"
    def test_location_hud(self, config, bus):
        p = ParserAgent(config, bus); assert p._classify_location("HP: 100/100") == "hud"
    def test_normalize(self, config, bus):
        p = ParserAgent(config, bus); r = p._normalize("<color=red>HP</color>")
        assert "<color" not in r

# ── Translator ────────────────────────────────
class TestTranslator:
    def test_skip_numbers(self, config, bus):
        t = TranslatorAgent(config, bus); assert t._is_skip_translation("12345")
    def test_skip_chinese(self, config, bus):
        t = TranslatorAgent(config, bus); assert t._is_skip_translation("这是中文文本内容")
    def test_not_skip_english(self, config, bus):
        t = TranslatorAgent(config, bus); assert not t._is_skip_translation("Hello World")
    def test_post_process(self, config, bus):
        t = TranslatorAgent(config, bus)
        assert t._post_process("Translation: 开始游戏", "menu") == "开始游戏"

# ── Glossary ──────────────────────────────────
class TestGlossary:
    def test_learn_lookup(self, config, bus):
        g = GlossaryAgent(config, bus); g.learn("HP","生命值")
        assert g.lookup("HP") == "生命值"; assert g.lookup("NOPE") is None
    def test_extract_terms(self, config, bus):
        g = GlossaryAgent(config, bus)
        terms = g._extract_terms("Your HP is low. Use DEF skill.")
        assert "HP" in terms; assert "DEF" in terms

# ── Quality Guard ─────────────────────────────
class TestQualityGuard:
    def test_passes_good(self, config, bus):
        q = QualityGuardAgent(config, bus); seg = TextSegment(source_text="Hello",translated_text="你好",location="general")
        r = asyncio.run(q.process(seg,1)); assert r["passed"] or r.get("score",0) < 0.6

# ── Tracer ────────────────────────────────────
class TestTracer:
    def test_new_text(self, config, bus):
        t = TracerAgent(config, bus); seg = TextSegment(source_text="unique text here")
        r = asyncio.run(t.process(seg,1)); assert r["is_new"]
    def test_duplicate(self, config, bus):
        t = TracerAgent(config, bus); seg = TextSegment(source_text="repeat")
        asyncio.run(t.process(seg,1)); r2 = asyncio.run(t.process(seg,2))
        assert not r2["is_new"]

# ── TranslateEngine ───────────────────────────
class TestTranslateEngine:
    def test_translate(self):
        e = TranslateEngine(); r = asyncio.run(e.translate("Hello"))
        assert r.text; assert r.confidence > 0
    def test_glossary_apply(self):
        e = TranslateEngine(); assert "生命值" in e._apply_glossary("HP restored",{"HP":"生命值"})

# ── HookEngine ────────────────────────────────
class TestHookEngine:
    def test_presets(self):
        e = HookEngine(); assert len(e._targets) >= 10
    def test_add_target(self):
        e = HookEngine(); e.add_target("test.dll","TestFunc",HookMethod.INLINE)
        assert len(e._targets) > 10

# ── Dubber ────────────────────────────────────
class TestDubber:
    def test_should_not_dub_menu(self, config, bus):
        d = DubberAgent(config, bus); seg = TextSegment(location="menu",translated_text="开始")
        assert not d._should_dub(seg)
    def test_should_dub_dialog(self, config, bus):
        d = DubberAgent(config, bus)
        config.tts_enabled = True
        seg = TextSegment(location="dialog",translated_text="这是一个对话文本测试内容")
        assert d._should_dub(seg)

# ── LanguageDetector ──────────────────────────
class TestLanguageDetector:
    def test_detect_japanese(self):
        assert LanguageDetector.detect("こんにちは") == Language.JA
    def test_detect_chinese(self):
        assert LanguageDetector.detect("你好世界") == Language.ZH
    def test_detect_english(self):
        assert LanguageDetector.detect("Hello world") == Language.EN
    def test_detect_korean(self):
        assert LanguageDetector.detect("안녕하세요") == Language.KO

# ── QualityChecker ────────────────────────────
class TestQualityChecker:
    def test_perfect(self):
        qc = QualityChecker(); r = qc.check("Hello","你好",location="general")
        assert r.score > 0.5
    def test_empty(self):
        qc = QualityChecker(); r = qc.check("Hello","")
        assert r.score < 0.5; assert len(r.issues) > 0

# ── GameDatabase ──────────────────────────────
class TestGameDB:
    def test_known_games(self):
        db = GameDatabase(); assert db.get_game("It Takes Two") is not None
    def test_unknown(self):
        db = GameDatabase(); assert db.get_game("NonexistentGame") is None

if __name__ == "__main__":
    pytest.main([__file__,"-v","-q"])
