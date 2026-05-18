"""
Config Presets — 游戏预设配置

为常见游戏提供开箱即用的配置。
每个预设包括：引擎类型、Hook建议、术语表、翻译风格。
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional
from .config import LangPair, GameGenre


@dataclass
class GamePreset:
    """游戏预设"""
    name: str
    engine: str
    genre: GameGenre
    hook_module: str = ""
    hook_functions: List[str] = field(default_factory=list)
    text_encoding: str = "utf-8"
    lang_pair: LangPair = LangPair.AUTO_ZH
    glossary: Dict[str, str] = field(default_factory=dict)
    regions: Dict[str, tuple] = field(default_factory=dict)
    notes: str = ""


# ── 预设库 ────────────────────────────────────

PRESETS: Dict[str, GamePreset] = {
    # UE4/UE5
    "It Takes Two": GamePreset(
        name="It Takes Two", engine="UE4", genre=GameGenre.ACTION,
        hook_module="ItTakesTwo.exe",
        hook_functions=["FSlateApplication::Render", "FText::Format"],
        glossary={"Cody": "科迪", "May": "小梅", "Dr. Hakim": "哈基姆博士",
                   "Book of Love": "爱之书", "The attic": "阁楼"},
        regions={"subtitle": (400, 800, 1120, 200), "dialog": (200, 500, 1520, 400)},
        notes="分屏双人合作，注意区分两位角色的对话"
    ),

    "Sifu": GamePreset(
        name="Sifu", engine="UE4", genre=GameGenre.FIGHTING,
        hook_module="Sifu-Win64-Shipping.exe",
        hook_functions=["FSlateApplication::Render"],
        glossary={"Takedown": "处决", "Parry": "格挡", "Dodge": "闪避",
                   "Structure": "架势", "Focus": "专注", "Shrine": "神龛"},
        regions={"subtitle": (200, 800, 1520, 200)},
        notes="功夫动作游戏，翻译保持武术风格"
    ),

    # RE Engine
    "Devil May Cry 5": GamePreset(
        name="Devil May Cry 5", engine="RE Engine", genre=GameGenre.ACTION,
        hook_module="DevilMayCry5.exe",
        hook_functions=["via.font.FontManager::RenderText"],
        glossary={"Devil Breaker": "恶魔破坏者", "Devil Trigger": "恶魔触发",
                   "Red Orb": "红魂", "Blue Orb": "蓝魂", "Style": "风格"},
        regions={"subtitle": (200, 800, 1520, 220), "menu": (300, 200, 1320, 680)},
        notes="华丽战斗风格，翻译保持酷炫"
    ),

    "Resident Evil RE:quiem": GamePreset(
        name="Resident Evil RE:quiem", engine="RE Engine", genre=GameGenre.HORROR,
        hook_module="re_chunk_000.pak",
        hook_functions=["via.font.FontManager::RenderText"],
        glossary={"Herb": "草药", "First Aid Spray": "急救喷雾",
                   "Typewriter": "打字机", "Save Room": "存档室"},
        regions={"subtitle": (200, 800, 1520, 200)},
        notes="恐怖生存，保持紧张氛围的翻译"
    ),

    # Godot
    "Pratfall": GamePreset(
        name="Pratfall", engine="Godot 4 .NET", genre=GameGenre.ACTION,
        hook_module="Pratfall.exe",
        hook_functions=["TextServer::Draw"],
        glossary={},
        regions={"subtitle": (200, 750, 1520, 200)},
        notes="Godot .NET 独立游戏"
    ),

    # Unity
    "Valheim": GamePreset(
        name="Valheim", engine="Unity", genre=GameGenre.RPG,
        hook_module="valheim.exe",
        hook_functions=["TextMeshProUGUI::InternalUpdate"],
        glossary={"Greydwarf": "灰矮人", "Troll": "巨魔", "Eikthyr": "艾克瑟",
                   "Meadows": "青青草原", "Black Forest": "黑暗林山"},
        regions={"subtitle": (200, 850, 1520, 180)},
        notes="维京生存游戏，保持北欧神话风格"
    ),

    "Green Hell": GamePreset(
        name="Green Hell", engine="Unity", genre=GameGenre.RPG,
        hook_module="GH.exe",
        hook_functions=["TextMeshProUGUI::InternalUpdate"],
        glossary={"Leech": "水蛭", "Bandage": "绷带", "Campfire": "篝火",
                   "Macaw": "金刚鹦鹉", "Jaguar": "美洲豹"},
        regions={"subtitle": (200, 850, 1520, 180), "hud": (0, 0, 400, 200)},
        notes="丛林生存游戏"
    ),

    # FromSoft
    "Elden Ring": GamePreset(
        name="Elden Ring", engine="FromSoft Proprietary", genre=GameGenre.ACTION,
        hook_module="eldenring.exe",
        hook_functions=["MsgRepository::GetMsg"],
        glossary={"Tarnished": "褪色者", "Grace": "赐福", "Runes": "卢恩",
                   "Maiden": "指头女巫", "Two Fingers": "双指",
                   "Roundtable Hold": "圆桌厅堂"},
        regions={"dialog": (200, 600, 1520, 400)},
        notes="魂系风格，翻译保持史诗感和晦涩"
    ),
}

# ── 快速查找 ──────────────────────────────────

def get_preset(game_name: str) -> Optional[GamePreset]:
    """根据游戏名查找预设（模糊匹配）"""
    name_lower = game_name.lower()
    for key, preset in PRESETS.items():
        if key.lower() in name_lower or name_lower in key.lower():
            return preset
    return None

def list_presets() -> List[str]:
    return list(PRESETS.keys())

def get_presets_by_genre(genre: GameGenre) -> List[GamePreset]:
    return [p for p in PRESETS.values() if p.genre == genre]

def get_presets_by_engine(engine: str) -> List[GamePreset]:
    engine_lower = engine.lower()
    return [p for p in PRESETS.values() if engine_lower in p.engine.lower()]


# ── 智能翻译策略选择 ──────────────────────────

STRATEGY_RECOMMENDATIONS = {
    GameGenre.ACTION: {"strategy": "parallel_vote", "priority": "accuracy",
                        "max_latency_ms": 2000},
    GameGenre.RPG: {"strategy": "best_quality", "priority": "literary_quality",
                     "max_latency_ms": 3000},
    GameGenre.FPS: {"strategy": "fastest", "priority": "speed",
                     "max_latency_ms": 1000},
    GameGenre.FIGHTING: {"strategy": "fastest", "priority": "speed",
                          "max_latency_ms": 1000},
    GameGenre.HORROR: {"strategy": "parallel_vote", "priority": "atmosphere",
                        "max_latency_ms": 2000},
    GameGenre.VISUAL_NOVEL: {"strategy": "best_quality",
                              "priority": "character_voice", "max_latency_ms": 5000},
}


def recommend_strategy(game_name: str) -> Dict:
    preset = get_preset(game_name)
    if preset:
        return STRATEGY_RECOMMENDATIONS.get(preset.genre, STRATEGY_RECOMMENDATIONS[GameGenre.ACTION])
    return STRATEGY_RECOMMENDATIONS[GameGenre.ACTION]
