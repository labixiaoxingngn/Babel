"""
Glossary 📖 — 术语库Agent

职责：维护游戏专有术语的一致性翻译。
- ChromaDB 向量存储
- 术语自动发现与学习
- 跨游戏术语迁移（"HP"在任何游戏都翻译为"生命值"）
- 上下文感知术语消歧（"Staff"→杖/员工/五线谱）
"""

import asyncio, json, logging, time, hashlib
from typing import Dict, Any, Set, Optional, List
from pathlib import Path
from core.agent_base import BabelAgent, AgentRole
from core.context_bus import ContextBus, BusEvent, TextSegment
from core.config import BabelConfig

logger = logging.getLogger(__name__)
try: import chromadb; HAS_CHROMA = True
except ImportError: HAS_CHROMA = False

class GlossaryAgent(BabelAgent):
    """术语库Agent"""

    def __init__(self, config: BabelConfig, bus: ContextBus):
        super().__init__(AgentRole.GLOSSARY, "Glossary", config, bus)
        self._store = Path(config.glossary_dir)
        self._store.mkdir(parents=True, exist_ok=True)
        self._client = None
        self._collection = None
        self._terms: Dict[str, str] = {}  # source→translated
        self._load()

    def interests(self) -> Set[BusEvent]:
        return {BusEvent.TEXT_PARSED}

    def _load(self):
        path = self._store / "terms.json"
        if path.exists():
            try: self._terms = json.loads(path.read_text())
            except Exception: pass
        if HAS_CHROMA:
            try:
                self._client = chromadb.PersistentClient(path=str(self._store))
                self._collection = self._client.get_or_create_collection("game_terms")
            except Exception: self._client = None

    def _save(self):
        (self._store / "terms.json").write_text(json.dumps(self._terms, ensure_ascii=False, indent=2))

    async def process(self, segment: Optional[TextSegment], cycle_id: int) -> Dict:
        if not segment:
            return {"lookups": 0}
        terms = self._extract_terms(segment.source_text)
        for term in terms:
            if term in self._terms:
                segment.glossary_terms.append(f"{term}→{self._terms[term]}")
                self.metrics.cache_hits += 1

        await self.bus.publish(BusMessage(
            event=BusEvent.GLOSSARY_LOOKUP, source_agent="glossary",
            text_segment=segment, cycle_id=cycle_id))
        return {"lookups": len(terms), "hits": sum(1 for t in terms if t in self._terms)}

    def _extract_terms(self, text: str) -> List[str]:
        """提取可能的术语（大写缩写、专有名词）"""
        import re
        terms = []
        for m in re.finditer(r'\b[A-Z]{2,}\b', text):
            terms.append(m.group())
        for m in re.finditer(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b', text):
            t = m.group()
            if len(t) > 3 and t[0].isupper():
                terms.append(t)
        return list(set(terms))

    def learn(self, source: str, translated: str):
        self._terms[source] = translated
        self._save()
        if self._collection:
            try: self._collection.add(ids=[hashlib.md5(source.encode()).hexdigest()[:16]],
                                       documents=[source], metadatas=[{"translated": translated}])
            except Exception: pass

    def lookup(self, term: str) -> Optional[str]:
        return self._terms.get(term)

    def get_stats(self) -> Dict:
        return {"total_terms": len(self._terms), "chromadb": self._collection is not None}
