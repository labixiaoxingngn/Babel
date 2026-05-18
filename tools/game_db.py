"""
Game Database — 游戏文本格式知识库

存储已知游戏的文本渲染信息：
- 引擎类型
- 文本渲染方式
- Hook 点建议
- 已知术语
- 社区贡献数据
"""

import json, logging
from typing import Dict, Any, List, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

class GameDatabase:
    """游戏数据库"""

    def __init__(self, db_path: str = "/data/babel/game_db.json"):
        self._path = Path(db_path)
        self._games: Dict[str, Dict] = {}
        self._load()
        if not self._games: self._init_defaults()

    def _load(self):
        if self._path.exists():
            try: self._games = json.loads(self._path.read_text())
            except Exception: pass

    def _save(self):
        self._path.write_text(json.dumps(self._games, ensure_ascii=False, indent=2))

    def _init_defaults(self):
        """初始化已知游戏数据"""
        defaults = {
            "It Takes Two": {
                "engine": "UE4", "text_render": "FSlateApplication::Render",
                "hook_module": "ItTakesTwo.exe",
                "text_encoding": "utf-8",
            },
            "Devil May Cry 5": {
                "engine": "RE Engine", "text_render": "via.font.FontManager",
                "hook_module": "re_chunk_000.pak",
            },
            "Sifu": {
                "engine": "UE4", "text_render": "FSlateApplication",
                "hook_module": "Sifu-Win64-Shipping.exe",
            },
            "Pratfall": {
                "engine": "Godot 4 .NET", "text_render": "TextServer::Draw",
                "hook_module": "Pratfall.exe",
            },
            "Elden Ring": {
                "engine": "FromSoft Proprietary", "text_render": "MsgRepository",
                "hook_module": "eldenring.exe",
            },
            "Valheim": {
                "engine": "Unity", "text_render": "TextMeshPro",
                "hook_module": "UnityPlayer.dll",
            },
        }
        for name, data in defaults.items():
            self._games[name] = {"known": data, "terms": {},
                                  "hooks_verified": False}

    def get_game(self, name: str) -> Optional[Dict]:
        for key, data in self._games.items():
            if name.lower() in key.lower(): return data
        return None

    def add_game(self, name: str, engine: str, hook_module: str):
        self._games[name] = {"known": {"engine": engine, "hook_module": hook_module},
                              "terms": {}, "hooks_verified": False}
        self._save()

    def add_term(self, game: str, source: str, translated: str):
        if game not in self._games: self._games[game] = {"known": {}, "terms": {}}
        self._games[game]["terms"][source] = translated; self._save()

    def get_stats(self) -> Dict:
        return {"games": len(self._games),
                "verified_hooks": sum(1 for g in self._games.values() if g.get("hooks_verified"))}
