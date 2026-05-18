"""
Translation Memory — 翻译记忆库

存储所有翻译对，支持模糊匹配和精确匹配。
跨项目/跨游戏共享翻译记忆。
"""

import hashlib, json, logging, time, re
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from dataclasses import dataclass, field
from difflib import SequenceMatcher

logger = logging.getLogger(__name__)

@dataclass
class TMEntry:
    source: str; target: str; context: str = ""; game: str = ""
    quality: float = 1.0; hits: int = 0; created: float = 0.0
    updated: float = 0.0; language_pair: str = "auto→zh"

class TranslationMemory:
    """翻译记忆库"""

    def __init__(self, db_path: str = "/data/babel/tm/tm.json"):
        self._path = Path(db_path); self._path.parent.mkdir(parents=True, exist_ok=True)
        self._entries: Dict[str, TMEntry] = {}
        self._index: Dict[str, List[str]] = {}  # word → [hashes]
        self._stats = {"exact_hits": 0, "fuzzy_hits": 0, "misses": 0, "entries": 0}
        self._load()

    def _load(self):
        if self._path.exists():
            try:
                data = json.loads(self._path.read_text())
                for item in data:
                    h = hashlib.md5(item["s"].encode()).hexdigest()
                    self._entries[h] = TMEntry(source=item["s"], target=item["t"],
                        context=item.get("c",""), game=item.get("g",""),
                        quality=item.get("q",1.0), hits=item.get("h",0),
                        created=item.get("cr",0), updated=item.get("up",0),
                        language_pair=item.get("lp","auto→zh"))
                    self._index_entry(h, item["s"])
                self._stats["entries"] = len(self._entries)
            except Exception as e: logger.error(f"TM load error: {e}")

    def _save(self):
        items = []
        for h, e in self._entries.items():
            items.append({"s":e.source,"t":e.target,"c":e.context,"g":e.game,
                           "q":e.quality,"h":e.hits,"cr":e.created,"up":e.updated,
                           "lp":e.language_pair})
        self._path.write_text(json.dumps(items, ensure_ascii=False))

    def _index_entry(self, h: str, text: str):
        words = set(re.findall(r'\b\w+\b', text.lower()))
        for w in words:
            if w not in self._index: self._index[w] = []
            if h not in self._index[w]: self._index[w].append(h)

    def lookup(self, text: str, min_similarity: float = 0.9) -> Optional[Tuple[str, float]]:
        """查找翻译（精确+模糊）"""
        h = hashlib.md5(text.encode()).hexdigest()
        # 精确匹配
        if h in self._entries:
            e = self._entries[h]; e.hits += 1; self._stats["exact_hits"] += 1
            return e.target, e.quality
        # 模糊匹配
        candidates = []
        words = set(re.findall(r'\b\w+\b', text.lower()))
        candidate_hashes = set()
        for w in words:
            if w in self._index: candidate_hashes.update(self._index[w])
        for ch in candidate_hashes:
            if ch in self._entries:
                e = self._entries[ch]
                sim = SequenceMatcher(None, text.lower(), e.source.lower()).ratio()
                if sim >= min_similarity:
                    candidates.append((sim * e.quality, e))
        if candidates:
            best = max(candidates, key=lambda x: x[0])
            self._stats["fuzzy_hits"] += 1
            return best[1].target, best[0]
        self._stats["misses"] += 1
        return None

    def add(self, source: str, target: str, context: str = "", game: str = "",
            quality: float = 1.0, language_pair: str = "auto→zh"):
        h = hashlib.md5(source.encode()).hexdigest()
        entry = TMEntry(source=source, target=target, context=context, game=game,
                         quality=quality, hits=1, created=time.time(),
                         updated=time.time(), language_pair=language_pair)
        self._entries[h] = entry; self._index_entry(h, source)
        self._stats["entries"] = len(self._entries)
        if len(self._entries) % 100 == 0: self._save()

    def get_stats(self) -> Dict:
        return {**self._stats, "file": str(self._path)}
