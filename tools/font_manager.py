"""
Font Manager — 游戏字体管理工具

管理游戏字体替换、中文字体回退、字体缓存。
支持 TrueType (.ttf) 和 OpenType (.otf)。
"""

import logging, shutil
from typing import Dict, List, Optional, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)

class FontManager:
    """字体管理器"""

    def __init__(self, font_dir: str = "/data/babel/fonts"):
        self._font_dir = Path(font_dir); self._font_dir.mkdir(parents=True, exist_ok=True)
        self._fonts: Dict[str, Dict] = {}  # name → {path, size, style}
        self._game_fonts: Dict[str, Dict] = {}  # game → {original→replacement}
        self._fallback_chain: List[str] = []
        self._scan()

    def _scan(self):
        """扫描系统和项目字体"""
        system_paths = [
            "/usr/share/fonts", "/usr/local/share/fonts",
            "C:\\Windows\\Fonts", "/System/Library/Fonts",
        ]
        # 系统字体
        for sp in system_paths:
            for ext in ("*.ttf", "*.ttc", "*.otf"):
                for f in Path(sp).rglob(ext) if Path(sp).exists() else []:
                    self._fonts[f.stem] = {"path": str(f), "size": f.stat().st_size}
        # 项目字体
        for ext in ("*.ttf", "*.ttc", "*.otf"):
            for f in self._font_dir.rglob(ext):
                self._fonts[f.stem] = {"path": str(f), "size": f.stat().st_size}

        # 中文字体优先级
        preferred = ["SimHei", "SimSun", "Microsoft YaHei", "WenQuanYi Zen Hei",
                      "WenQuanYi Micro Hei", "Noto Sans CJK SC", "Source Han Sans CN",
                      "Droid Sans Fallback", "DejaVu Sans"]
        self._fallback_chain = [n for n in preferred if n in self._fonts]

    def get_font(self, name: str) -> Optional[str]:
        f = self._fonts.get(name); return f["path"] if f else None

    def get_fallback(self) -> Optional[str]:
        for name in self._fallback_chain:
            path = self.get_font(name)
            if path: return path
        return None

    def list_fonts(self) -> List[str]: return list(self._fonts.keys())
    def list_chinese_fonts(self) -> List[str]:
        return [n for n in self._fonts if any(kw in n.lower() for kw in
                ["cjk","chinese","cn","sc","hei","song","ming","kai","yuan","fang"])]

    def add_font(self, path: str, name: str = ""):
        p = Path(path)
        if not p.exists(): return
        dest = self._font_dir / p.name; shutil.copy2(path, dest)
        n = name or p.stem; self._fonts[n] = {"path":str(dest),"size":dest.stat().st_size}
        if n not in self._fallback_chain: self._fallback_chain.append(n)

    def register_game_font(self, game: str, original: str, replacement: str):
        if game not in self._game_fonts: self._game_fonts[game] = {}
        self._game_fonts[game][original] = replacement

    def get_replacements(self, game: str = "") -> Dict[str, str]:
        if game and game in self._game_fonts: return self._game_fonts[game]
        all_r = {}
        for g, fonts in self._game_fonts.items(): all_r.update(fonts)
        return all_r

    def get_stats(self) -> Dict:
        return {"total_fonts": len(self._fonts), "chinese_fonts": len(self.list_chinese_fonts()),
                "game_configs": len(self._game_fonts), "fallback_chain": self._fallback_chain[:5]}
