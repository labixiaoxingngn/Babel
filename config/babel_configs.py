"""
Babel Configs — 大型配置文件

包含：
- 完整游戏预设库
- 翻译模型配置
- Hook 点配置
- 语言对配置
- 质量阈值
- 性能调优参数
"""

import json
from typing import Dict, Any, List
from pathlib import Path

# ── 游戏预设（完整版）───────────────────────────

FULL_GAME_PRESETS = {
    "It Takes Two": {"engine":"UE4","genre":"action","hook":"FSlateApplication",
        "terms":{"Cody":"科迪","May":"小梅","Dr. Hakim":"哈基姆博士",
                  "Book of Love":"爱之书","Vacuum":"吸尘器","Nails":"钉子"}},
    "Sifu": {"engine":"UE4","genre":"fighting","hook":"FSlateApplication",
        "terms":{"Takedown":"处决","Parry":"格挡","Dodge":"闪避","Shrine":"神龛"}},
    "Devil May Cry 5": {"engine":"RE Engine","genre":"action",
        "terms":{"Devil Breaker":"恶魔破坏者","Red Orb":"红魂","Blue Orb":"蓝魂"}},
    "Elden Ring": {"engine":"FromSoft","genre":"action",
        "terms":{"Tarnished":"褪色者","Grace":"赐福","Runes":"卢恩","Maiden":"指头女巫"}},
    "Valheim": {"engine":"Unity","genre":"survival",
        "terms":{"Greydwarf":"灰矮人","Troll":"巨魔","Meadows":"青青草原"}},
    "Pratfall": {"engine":"Godot 4 .NET","genre":"platformer"},
    "Green Hell": {"engine":"Unity","genre":"survival",
        "terms":{"Leech":"水蛭","Bandage":"绷带","Campfire":"篝火","Jaguar":"美洲豹"}},
    "Enshrouded": {"engine":"Proprietary","genre":"survival","hook":"TextMeshPro"},
    "Sons Of The Forest": {"engine":"Unity","genre":"horror",
        "terms":{"Cannibal":"食人族","Mutant":"变异体","GPS":"GPS定位器"}},
    "The Forest": {"engine":"Unity","genre":"horror",
        "terms":{"Cannibal":"野人","Mutant":"变异体","Plane Axe":"飞机斧"}},
    "7 Days To Die": {"engine":"Unity","genre":"survival",
        "terms":{"Zombie":"僵尸","Blood Moon":"血月","Forge":"熔炉"}},
    "Palworld": {"engine":"UE5","genre":"survival",
        "terms":{"Pal":"帕鲁","Pal Sphere":"帕鲁球","Paldeck":"帕鲁图鉴"}},
    "Soulmask": {"engine":"UE4","genre":"survival"},
    "Icarus": {"engine":"UE4","genre":"survival",
        "terms":{"Prospect":"勘探任务","Drop Pod":"空降仓","Exotic":"异质"}},
    "ChainedTogether": {"engine":"Unity","genre":"platformer"},
    "BlazblueEntropyEffect": {"engine":"Proprietary","genre":"action"},
    "Raft": {"engine":"Unity","genre":"survival",
        "terms":{"Shark":"鲨鱼","Plank":"木板","Scrap":"废料"}},
    "Super Bunny Man": {"engine":"Unity","genre":"platformer"},
    "Pummel Party": {"engine":"Unity","genre":"party"},
    "Heave Ho": {"engine":"Unity","genre":"platformer"},
    "Unspottable": {"engine":"Unity","genre":"party"},
    "Windrose Demo": {"engine":"Godot","genre":"rpg"},
    "PEAK": {"engine":"Godot","genre":"platformer"},
    "Fish Stick Protocol": {"engine":"Unity","genre":"puzzle"},
    "ScapeGoat": {"engine":"Unity","genre":"action"},
    "We Gotta Go": {"engine":"Unity","genre":"platformer"},
}

# ── 模型配置 ────────────────────────────────────

MODEL_CONFIGS = {
    "deepseek-v4-pro": {"max_tokens": 4096, "temperature": 0.3,
        "strength": "deep_reasoning", "cost_per_1k": 0.001, "avg_latency_ms": 3000},
    "claude-sonnet-4": {"max_tokens": 4096, "temperature": 0.3,
        "strength": "literary_quality", "cost_per_1k": 0.003, "avg_latency_ms": 4000},
    "gemini-2.5-flash": {"max_tokens": 2048, "temperature": 0.5,
        "strength": "fast_accurate", "cost_per_1k": 0.00015, "avg_latency_ms": 2000},
    "mimo-v2.5": {"max_tokens": 2048, "temperature": 0.3,
        "strength": "cost_effective", "cost_per_1k": 0.0001, "avg_latency_ms": 3000},
}

# ── 语言对配置 ──────────────────────────────────

LANG_PAIRS = {
    "en→zh": {"source":"en","target":"zh","name":"英译中","chars_ratio":0.6},
    "ja→zh": {"source":"ja","target":"zh","name":"日译中","chars_ratio":0.8},
    "ko→zh": {"source":"ko","target":"zh","name":"韩译中","chars_ratio":0.7},
    "ru→zh": {"source":"ru","target":"zh","name":"俄译中","chars_ratio":0.7},
    "fr→zh": {"source":"fr","target":"zh","name":"法译中","chars_ratio":0.6},
    "de→zh": {"source":"de","target":"zh","name":"德译中","chars_ratio":0.5},
    "es→zh": {"source":"es","target":"zh","name":"西译中","chars_ratio":0.6},
}

# ── 翻译质量阈值 ────────────────────────────────

QUALITY_THRESHOLDS = {
    "completeness": 0.3,   # 最小完整性比例
    "fluency": 0.5,         # 最小流畅度
    "min_confidence": 0.6,  # 翻译最低置信度
    "max_retries": 3,       # 最大重试次数
}

# ── Hook 性能调优 ───────────────────────────────

HOOK_TUNING = {
    "max_hooks": 50,
    "flush_interval_ms": 200,
    "buffer_max_entries": 1000,
    "dedup_ttl_seconds": 30.0,
    "frame_diff_threshold": 0.02,
}

# ── 导出 ────────────────────────────────────────

def export_configs(path: str = "/data/babel/output/babel_configs.json"):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps({
        "games": FULL_GAME_PRESETS,
        "models": MODEL_CONFIGS,
        "lang_pairs": LANG_PAIRS,
        "quality": QUALITY_THRESHOLDS,
        "hook_tuning": HOOK_TUNING,
    }, ensure_ascii=False, indent=2))
    return path
