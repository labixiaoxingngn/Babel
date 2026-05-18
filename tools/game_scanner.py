"""
Game Scanner — 游戏扫描与识别工具

自动扫描安装的游戏，识别引擎、文本渲染方式。
支持：
- Steam 游戏库扫描
- 进程扫描
- 二进制引擎指纹识别
- 文本文件发现
"""

import os, subprocess, logging, re
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class ScannedGame:
    name: str; path: str; engine: str = "unknown"
    exe_path: str = ""; text_files: List[str] = None
    engine_confidence: float = 0.0
    def __post_init__(self): self.text_files = self.text_files or []

class GameScanner:
    """游戏扫描器"""

    ENGINE_SIGNATURES = {
        "UE4": [("*.uasset", 5), ("*.uexp", 4), ("UE4Game", 3), ("UnrealEngine", 3)],
        "UE5": [("*.uasset", 5), ("UE5Game", 3), ("UnrealEngine5", 3)],
        "Unity": [("UnityPlayer.dll", 5), ("*.assets", 3), ("globalgamemanagers", 3)],
        "Godot": [("*.pck", 4), ("*.godot", 5), ("GodotSharp", 3)],
        "RE Engine": [("re_chunk_000.pak", 5), ("*.msg.", 3)],
        "Source 2": [("*.vpk", 5), ("gameinfo.gi", 4)],
    }

    TEXT_EXTENSIONS = [".txt", ".locres", ".msg", ".srt", ".ass", ".vtt", ".csv",
                        ".json", ".xml", ".ini", ".cfg", ".lang", ".po", ".mo"]

    def __init__(self):
        self._games: List[ScannedGame] = []
        self._steam_paths = [
            Path.home() / ".steam/steam/steamapps/common",
            "C:\\Program Files (x86)\\Steam\\steamapps\\common",
            "/mnt/hgfs/common",
        ]

    def scan_all(self) -> List[ScannedGame]:
        """扫描所有来源"""
        self.scan_steam(); self.scan_mnt_hgfs()
        return self._games

    def scan_steam(self):
        for base in self._steam_paths:
            if not Path(base).exists(): continue
            for d in Path(base).iterdir():
                if d.is_dir() and not d.name.startswith('.'):
                    game = self._analyze_directory(d)
                    if game: self._games.append(game)

    def scan_mnt_hgfs(self):
        """扫描 /mnt/hgfs/common/"""
        base = Path("/mnt/hgfs/common")
        if not base.exists(): return
        for d in base.iterdir():
            if d.is_dir():
                game = self._analyze_directory(d)
                if game: self._games.append(game)

    def _analyze_directory(self, path: Path) -> Optional[ScannedGame]:
        """分析目录，识别游戏"""
        name = path.name
        engine, confidence = self._detect_engine(path)
        exe = self._find_exe(path)
        text_files = self._find_text_files(path)

        if engine != "unknown" or exe or text_files:
            return ScannedGame(name=name, path=str(path), engine=engine,
                                exe_path=exe or "", text_files=text_files,
                                engine_confidence=confidence)
        return None

    def _detect_engine(self, path: Path) -> Tuple[str, float]:
        """检测游戏引擎"""
        scores = {}
        for engine, sigs in self.ENGINE_SIGNATURES.items():
            score = 0; max_score = sum(s[1] for s in sigs)
            for pattern, weight in sigs:
                if list(path.rglob(pattern)):
                    score += weight
            if score > 0: scores[engine] = score / max_score

        if scores: return max(scores, key=scores.get), max(scores.values())
        return "unknown", 0.0

    def _find_exe(self, path: Path) -> Optional[str]:
        for pattern in ["*.exe", "*.x86_64", "*.bin"]:
            for f in path.rglob(pattern):
                if f.stat().st_size > 10000: return str(f)
        return None

    def _find_text_files(self, path: Path) -> List[str]:
        found = []
        for ext in self.TEXT_EXTENSIONS[:5]:
            for f in path.rglob(f"*{ext}"):
                found.append(str(f))
                if len(found) >= 20: return found
        return found

    def get_games(self) -> List[ScannedGame]: return self._games
    def get_by_engine(self, engine: str) -> List[ScannedGame]:
        return [g for g in self._games if engine.lower() in g.engine.lower()]
