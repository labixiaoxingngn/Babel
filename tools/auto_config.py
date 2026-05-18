"""
Auto Config — 自动配置生成器

根据游戏自动生成最优的 Babel 配置。
包括：Hook点选择、翻译模型选择、区域设置、术语导入。
"""

import logging
from typing import Dict, Any, List, Optional
from pathlib import Path
from .game_scanner import GameScanner, ScannedGame
from .game_db import GameDatabase
from .language_detector import LanguageDetector

logger = logging.getLogger(__name__)


class AutoConfigGenerator:
    """自动配置生成器"""

    def __init__(self):
        self._scanner = GameScanner()
        self._db = GameDatabase()

    def generate(self, game_path: str) -> Dict[str, Any]:
        """为指定游戏生成配置"""
        game = self._scanner._analyze_directory(Path(game_path))
        if not game:
            return self._default_config(game_path)

        config = {
            "game": game.name,
            "engine": game.engine,
            "hook": {},
            "translation": {},
            "ocr": {},
            "tts": {},
        }

        # Hook 配置
        config["hook"] = self._gen_hook_config(game)

        # 翻译配置
        config["translation"] = self._gen_translation_config(game)

        # OCR 配置
        config["ocr"] = self._gen_ocr_config(game)

        # TTS 配置
        config["tts"] = {"enabled": True, "voice": self._pick_voice(game)}

        # 游戏数据库补充
        db_data = self._db.get_game(game.name)
        if db_data:
            config["known_terms"] = db_data.get("terms", {})

        return config

    def _gen_hook_config(self, game: ScannedGame) -> Dict:
        config = {"method": "auto", "targets": []}

        engine_hooks = {
            "UE4": ["FSlateApplication::Render", "FText::Format"],
            "UE5": ["FSlateApplication::Render", "FText::Format"],
            "Unity": ["TextMeshProUGUI::InternalUpdate"],
            "Godot": ["TextServer::Draw"],
            "RE Engine": ["via.font.FontManager::RenderText"],
        }

        if game.engine in engine_hooks:
            config["targets"] = engine_hooks[game.engine]
            config["method"] = "inline"

        # 后备
        config["targets"].extend(["gdi32.dll!TextOutW", "gdi32.dll!DrawTextW"])
        return config

    def _gen_translation_config(self, game: ScannedGame) -> Dict:
        genre_strategies = {
            "action": "parallel_vote",
            "rpg": "best_quality",
            "fighting": "fastest",
            "horror": "parallel_vote",
            "survival": "parallel_vote",
            "platformer": "fastest",
        }

        return {
            "strategy": "parallel_vote",
            "models": ["deepseek-v4-pro", "gemini-2.5-flash", "mimo-v2.5"],
            "source_lang": "auto",
            "target_lang": "zh",
            "term_glossary": True,
        }

    def _gen_ocr_config(self, game: ScannedGame) -> Dict:
        return {
            "enabled": True,
            "engine": "easyocr",
            "languages": ["en", "ch_sim", "ja"],
            "regions": {
                "subtitle": [200, 750, 1520, 200],
                "dialog": [200, 500, 1520, 400],
                "menu": [300, 100, 1320, 880],
            }
        }

    def _pick_voice(self, game: ScannedGame) -> str:
        genre_voices = {
            "action": "hero_male", "rpg": "narrator_male",
            "horror": "narrator_male", "platformer": "narrator_female",
        }
        return "narrator_female"

    def _default_config(self, path: str) -> Dict:
        return self.generate(path)  # 递归使用通用配置
