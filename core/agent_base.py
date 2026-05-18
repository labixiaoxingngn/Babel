"""
BabelAgent — 翻译Agent基类

8个翻译Agent的抽象基类。每个Agent处理翻译流水线的一个环节。
"""

import asyncio
import time
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Set, Optional
from dataclasses import dataclass, field
from enum import Enum

from .context_bus import ContextBus, BusEvent, BusMessage, TextSegment
from .config import BabelConfig

logger = logging.getLogger(__name__)


class AgentRole(Enum):
    HOOKER = "hooker"
    OCREYE = "ocrey"
    PARSER = "parser"
    GLOSSARY = "glossary"
    TRANSLATOR = "translator"
    INJECTOR = "injector"
    DUBBER = "dubber"
    MAESTRO = "maestro"


@dataclass
class AgentMetrics:
    cycles: int = 0
    texts_processed: int = 0
    total_tokens: int = 0
    total_latency_ms: float = 0.0
    errors: int = 0
    cache_hits: int = 0

    @property
    def avg_latency_ms(self) -> float:
        return self.total_latency_ms / max(1, self.cycles)


class BabelAgent(ABC):
    """翻译Agent基类"""

    def __init__(self, role: AgentRole, name: str, config: BabelConfig, bus: ContextBus):
        self.role = role
        self.name = name
        self.config = config
        self.bus = bus
        self.metrics = AgentMetrics()
        self._active = False
        self._error_count = 0

        for event in self.interests():
            bus.subscribe(event, self._on_event)

    @abstractmethod
    def interests(self) -> Set[BusEvent]: ...

    @abstractmethod
    async def process(self, segment: Optional[TextSegment], cycle_id: int) -> Dict[str, Any]: ...

    async def _on_event(self, msg: BusMessage):
        if not self._active:
            return

    async def run_cycle(self, cycle_id: int) -> Dict[str, Any]:
        t0 = time.time()
        result = {"agent": self.name, "cycle_id": cycle_id, "success": False}
        try:
            segments = self.bus.get_cycle_segments(cycle_id)
            segment = segments[-1] if segments else None
            output = await self.process(segment, cycle_id)
            result.update(output)
            result["success"] = True
            self._error_count = 0
        except Exception as e:
            logger.error(f"[{self.name}] Cycle {cycle_id}: {e}")
            self._error_count += 1
            self.metrics.errors += 1
            result["error"] = str(e)
        finally:
            elapsed = (time.time() - t0) * 1000
            self.metrics.cycles += 1
            self.metrics.total_latency_ms += elapsed
            result["latency_ms"] = elapsed
        return result

    async def activate(self):
        self._active = True
        self._error_count = 0
    async def deactivate(self):
        self._active = False
    def is_active(self) -> bool:
        return self._active
    def is_circuit_broken(self) -> bool:
        return self._error_count >= 5

    def get_metrics(self) -> Dict[str, Any]:
        return {
            "role": self.role.value, "name": self.name, "active": self._active,
            "cycles": self.metrics.cycles, "texts": self.metrics.texts_processed,
            "tokens": self.metrics.total_tokens, "errors": self.metrics.errors,
            "avg_latency_ms": self.metrics.avg_latency_ms,
        }
