"""
Glossary Engine — 术语库引擎

游戏术语管理：自动发现、翻译一致性、跨游戏迁移
"""

import asyncio, json, logging, time, hashlib, re
from typing import Dict, Any, List, Optional, Set, Tuple
from pathlib import Path
from collections import defaultdict

logger = logging.getLogger(__name__)

try: import chromadb; HAS_CHROMA = True
except ImportError: HAS_CHROMA = False

class GlossaryEngine:
    """术语库引擎"""

    def __init__(self, store_dir: str = "/data/babel/glossary/store"):
        self._store = Path(store_dir); self._store.mkdir(parents=True, exist_ok=True)
        self._terms: Dict[str, str] = {}           # source → translated
        self._context_terms: Dict[str, Dict[str, str]] = {}  # context → {source → translated}
        self._aliases: Dict[str, str] = {}         # alias → canonical
        self._games: Dict[str, Set[str]] = defaultdict(set)  # game → {terms}
        self._client = None; self._collection = None
        self._load()
        if HAS_CHROMA:
            try:
                self._client = chromadb.PersistentClient(path=str(self._store))
                self._collection = self._client.get_or_create_collection("game_terms")
            except Exception: self._client = None

    def _load(self):
        for f in self._store.glob("*.json"):
            try:
                data = json.loads(f.read_text())
                for k, v in data.get("terms", {}).items(): self._terms[k] = v
                for k, v in data.get("context", {}).items(): self._context_terms[k] = v
            except Exception: pass

    def _save(self):
        (self._store / "terms.json").write_text(json.dumps({
            "terms": self._terms, "context": self._context_terms,
            "aliases": self._aliases,
        }, ensure_ascii=False, indent=2))

    def lookup(self, term: str, context: str = "") -> Optional[str]:
        if context and context in self._context_terms:
            if term in self._context_terms[context]:
                return self._context_terms[context][term]
        canonical = self._aliases.get(term, term)
        return self._terms.get(canonical)

    def learn(self, source: str, translated: str, context: str = "",
              game: str = ""):
        self._terms[source] = translated
        if context:
            if context not in self._context_terms:
                self._context_terms[context] = {}
            self._context_terms[context][source] = translated
        if game: self._games[game].add(source)
        if self._collection:
            try: self._collection.add(ids=[hashlib.md5(source.encode()).hexdigest()[:16]],
                                       documents=[source], metadatas=[{"translated": translated, "game": game}])
            except Exception: pass
        self._save()

    def add_alias(self, alias: str, canonical: str):
        self._aliases[alias] = canonical

    def extract_terms(self, text: str) -> List[str]:
        terms = set()
        for m in re.finditer(r'\b[A-Z]{2,}\b', text): terms.add(m.group())
        for m in re.finditer(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3}\b', text):
            t = m.group()
            if len(t) > 3 and not t.lower() in {"the","and","for","with","from","this","that"}: terms.add(t)
        return list(terms)

    def get_stats(self) -> Dict:
        return {"total_terms": len(self._terms), "games": len(self._games),
                "contexts": len(self._context_terms), "aliases": len(self._aliases)}
