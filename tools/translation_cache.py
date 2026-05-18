"""
Translation Cache — 翻译缓存引擎

多层缓存策略：
L1: 内存 LRU (毫秒级)
L2: Redis (毫秒级，跨进程共享)  
L3: SQLite/JSON (持久化)
"""

import asyncio, json, hashlib, logging, time, threading
from typing import Dict, Any, Optional, Tuple
from collections import OrderedDict
from pathlib import Path

logger = logging.getLogger(__name__)

class LRUCache:
    """LRU 内存缓存"""
    def __init__(self, max_size: int = 10000):
        self._cache: OrderedDict = OrderedDict()
        self._max_size = max_size
        self._lock = threading.Lock()
        self._hits = 0; self._misses = 0

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                self._hits += 1
                return self._cache[key]
            self._misses += 1; return None

    def set(self, key: str, value: Any):
        with self._lock:
            if key in self._cache: self._cache.move_to_end(key)
            self._cache[key] = value
            while len(self._cache) > self._max_size:
                self._cache.popitem(last=False)

    def clear(self):
        with self._lock: self._cache.clear()

    @property
    def hit_rate(self) -> float:
        total = self._hits + self._misses
        return self._hits / max(1, total)

    @property
    def size(self) -> int: return len(self._cache)


class TranslationCache:
    """翻译缓存引擎"""

    def __init__(self, persist_dir: str = "/data/babel/cache",
                 max_memory: int = 10000):
        self._l1 = LRUCache(max_memory)
        self._dir = Path(persist_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._disk_path = self._dir / "translations.json"
        self._disk_cache: Dict[str, Dict] = {}
        self._load_disk()

    def _load_disk(self):
        if self._disk_path.exists():
            try: self._disk_cache = json.loads(self._disk_path.read_text())
            except Exception: pass

    def _save_disk(self):
        try:
            items = dict(list(self._disk_cache.items())[-50000:])
            self._disk_path.write_text(json.dumps(items, ensure_ascii=False))
        except Exception as e: logger.error(f"Cache save error: {e}")

    def get(self, text: str) -> Optional[str]:
        h = hashlib.md5(text.encode()).hexdigest()
        # L1
        result = self._l1.get(h)
        if result: return result
        # L3
        entry = self._disk_cache.get(h)
        if entry:
            translated = entry.get("t")
            if translated:
                self._l1.set(h, translated)
                return translated
        return None

    def set(self, text: str, translated: str, model: str = "",
            confidence: float = 0.0):
        h = hashlib.md5(text.encode()).hexdigest()
        self._l1.set(h, translated)
        self._disk_cache[h] = {"t": translated, "m": model, "c": confidence}
        if len(self._disk_cache) % 100 == 0: self._save_disk()

    def get_stats(self) -> Dict:
        return {"l1_size": self._l1.size, "l1_hit_rate": self._l1.hit_rate,
                "disk_entries": len(self._disk_cache)}
