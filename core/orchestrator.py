"""
BabelOrchestrator — 翻译DAG编排引擎

8 Agent 通过6层DAG协作完成实时翻译。

DAG结构（Kahn拓扑排序）：
  第1层: Hooker ∥ OCREye           (并行 — 文本捕获)
  第2层: Parser                     (解析+语境标注)
  第3层: Glossary                   (术语一致性查询)
  第4层: Translator                 (AI翻译)
  第5层: Injector ∥ Dubber          (并行 — 注入+配音)
  第6层: 质量校验                    (内部校验)
"""

import asyncio
import time
import logging
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from collections import deque

from .config import BabelConfig, PipelineState
from .context_bus import ContextBus, BusEvent, BusMessage, TextSegment
from .agent_base import BabelAgent, AgentRole

logger = logging.getLogger(__name__)


# DAG 拓扑定义：{角色: [依赖的角色]}
TRANSLATION_DAG: Dict[AgentRole, List[AgentRole]] = {
    AgentRole.MAESTRO:    [],
    AgentRole.HOOKER:     [],
    AgentRole.OCREYE:     [],
    AgentRole.PARSER:     [AgentRole.HOOKER, AgentRole.OCREYE],
    AgentRole.GLOSSARY:   [AgentRole.PARSER],
    AgentRole.TRANSLATOR: [AgentRole.GLOSSARY],
    AgentRole.INJECTOR:   [AgentRole.TRANSLATOR],
    AgentRole.DUBBER:     [AgentRole.TRANSLATOR],
}


def get_dag_layers() -> List[List[AgentRole]]:
    return [
        [AgentRole.HOOKER, AgentRole.OCREYE],      # 第1层：文本捕获并行
        [AgentRole.PARSER],                          # 第2层：解析
        [AgentRole.GLOSSARY],                        # 第3层：术语
        [AgentRole.TRANSLATOR],                      # 第4层：翻译
        [AgentRole.INJECTOR, AgentRole.DUBBER],      # 第5层：注入+配音并行
    ]


@dataclass
class TranslationSnapshot:
    """翻译流水线快照"""
    cycle_id: int
    state: PipelineState
    start_time: float
    end_time: float = 0.0
    source_text: str = ""
    translated_text: str = ""
    model_used: str = ""
    cached: bool = False
    errors: List[str] = field(default_factory=list)
    token_estimate: int = 0


class BabelOrchestrator:
    """翻译DAG编排引擎"""

    def __init__(self, config: BabelConfig, bus: ContextBus):
        self.config = config
        self.bus = bus
        self.agents: Dict[AgentRole, BabelAgent] = {}
        self._state = PipelineState.IDLE
        self._cycle_id = 0
        self._running = False
        self._circuit_broken = False
        self._history: deque = deque(maxlen=200)
        self._snapshot: Optional[TranslationSnapshot] = None
        self._stats = {"cycles": 0, "texts_translated": 0, "total_tokens": 0,
                        "cache_hits": 0, "errors": 0}

    def register(self, agent: BabelAgent):
        self.agents[agent.role] = agent
        logger.info(f"Registered: [{agent.role.value}] {agent.name}")

    def has_dag_ready(self) -> bool:
        required = set(TRANSLATION_DAG.keys()) - {AgentRole.MAESTRO}
        return required.issubset(set(self.agents.keys()))

    async def start(self):
        if not self.has_dag_ready():
            raise RuntimeError("DAG not ready")
        self._running = True
        self._circuit_broken = False
        logger.info("Babel translation pipeline started")
        while self._running:
            try:
                await self._execute_cycle()
            except Exception as e:
                logger.error(f"Cycle {self._cycle_id}: {e}")
                self._stats["errors"] += 1
                if self._stats["errors"] >= 10:
                    self._circuit_broken = True
                    break
            await asyncio.sleep(0.1)

    async def stop(self):
        self._running = False
        for a in self.agents.values():
            await a.deactivate()

    async def _execute_cycle(self):
        self._cycle_id += 1
        cycle_id = self._cycle_id
        snapshot = TranslationSnapshot(cycle_id=cycle_id, state=PipelineState.HOOKING,
                                        start_time=time.time())

        await self.bus.publish(BusMessage(event=BusEvent.PIPELINE_START,
                                            source_agent="maestro", cycle_id=cycle_id))

        for layer in get_dag_layers():
            tasks = []
            for role in layer:
                agent = self.agents.get(role)
                if agent and agent.is_active() and not agent.is_circuit_broken():
                    tasks.append(agent.run_cycle(cycle_id))
            if tasks:
                results = await asyncio.gather(*tasks, return_exceptions=True)
                for r in results:
                    if isinstance(r, dict):
                        snapshot.token_estimate += r.get("token_estimate", 0)
                        if r.get("translated_text"):
                            snapshot.translated_text = r["translated_text"]
                            snapshot.model_used = r.get("model_used", "")
                        if r.get("cached"):
                            snapshot.cached = True
                        if r.get("error"):
                            snapshot.errors.append(r["error"])

        snapshot.end_time = time.time()
        self._history.append(snapshot)
        self._stats["cycles"] += 1
        if snapshot.translated_text:
            self._stats["texts_translated"] += 1
        if snapshot.cached:
            self._stats["cache_hits"] += 1
        self._stats["total_tokens"] += snapshot.token_estimate

        await self.bus.publish(BusMessage(event=BusEvent.PIPELINE_END,
                                            source_agent="maestro", cycle_id=cycle_id))
        self.bus.clear_cycle(cycle_id - 100)

    async def translate_text(self, text: str, context: str = "") -> TranslationSnapshot:
        """直接翻译一段文本（同步接口）"""
        cid = self._cycle_id + 1
        seg = TextSegment(id=f"direct_{cid}", source_text=text, context=context,
                           source_lang=self.config.lang_pair.source,
                           target_lang=self.config.lang_pair.target,
                           capture_method="direct")
        await self.bus.publish(BusMessage(event=BusEvent.TEXT_HOOKED, source_agent="api",
                                            text_segment=seg, cycle_id=cid))
        await self._execute_cycle()
        return self._history[-1] if self._history else None

    def get_status(self) -> Dict:
        agent_metrics = {r.value: a.get_metrics() for r, a in self.agents.items()}
        return {"state": self._state.value, "running": self._running,
                "cycle_id": self._cycle_id, **self._stats, "agents": agent_metrics}


    # ── 扩展功能 ──────────────────────────────

    async def translate_stream(self, text_generator) -> List[Any]:
        """流式翻译：持续翻译文本流"""
        results = []
        async for text in text_generator:
            snap = await self.translate_text(text)
            results.append(snap)
        return results

    async def translate_with_quality(self, text: str, context: str = "",
                                      min_score: float = 0.6):
        """带质量检查的翻译"""
        snap = await self.translate_text(text, context)
        if not snap or not snap.translated_text:
            return None, None, "no_translation"
        # 路由到 QualityGuard
        qg = self.agents.get(AgentRole.INJECTOR)  # QualityGuard 用了 INJECTOR role
        if qg and hasattr(qg, '_checker'):
            report = qg._checker.check(text, snap.translated_text)
            if report.score >= min_score:
                return snap, report, None
            else:
                return snap, report, report.issues
        return snap, None, None

    def get_agent_metrics(self):
        """获取所有 Agent 的详细指标"""
        return {
            role.value: agent.get_metrics()
            for role, agent in self.agents.items()
        }

    def get_pipeline_summary(self) -> dict:
        """获取流水线摘要"""
        snapshots = list(self._history)[-10:]
        return {
            "recent_cycles": len(snapshots),
            "avg_duration_ms": sum((s.end_time - s.start_time) * 1000 for s in snapshots) / max(1, len(snapshots)),
            "cache_hit_rate": sum(1 for s in snapshots if s.cached) / max(1, len(snapshots)),
            "models_used": list(set(s.model_used for s in snapshots if s.model_used)),
        }

    def export_report(self) -> dict:
        """导出完整报告"""
        return {
            "stats": self._stats,
            "agents": self.get_agent_metrics(),
            "pipeline": self.get_pipeline_summary(),
            "state": self._state.value,
            "circuit_broken": self._circuit_broken,
        }
