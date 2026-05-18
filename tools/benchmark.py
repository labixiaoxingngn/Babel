"""
Benchmark Tool — Babel 翻译性能基准测试

测试指标：
- 单句翻译延迟
- 批量翻译吞吐量
- 缓存命中率
- 内存占用
- 各模型性能对比
"""

import asyncio, time, json, logging
from typing import Dict, List
from dataclasses import dataclass, field
from translate.engine import TranslateEngine, TranslateStrategy

logger = logging.getLogger(__name__)

@dataclass
class BenchResult:
    name: str; total_texts: int = 0; total_time_ms: float = 0
    avg_latency_ms: float = 0; texts_per_second: float = 0
    cache_hits: int = 0; errors: int = 0

class BenchmarkRunner:
    """基准测试运行器"""

    def __init__(self, engine: TranslateEngine = None):
        self._engine = engine or TranslateEngine()

    async def bench_single(self, text: str, iterations: int = 10) -> BenchResult:
        """单句重复翻译测试"""
        result = BenchResult(name="single", total_texts=iterations)
        t0 = time.time()
        for _ in range(iterations):
            try:
                r = await self._engine.translate(text)
                if r.text: result.total_texts += 1
            except Exception: result.errors += 1
        result.total_time_ms = (time.time() - t0) * 1000
        if result.total_texts: result.avg_latency_ms = result.total_time_ms / result.total_texts
        return result

    async def bench_batch(self, texts: List[str]) -> BenchResult:
        """批量翻译测试"""
        result = BenchResult(name="batch", total_texts=len(texts))
        t0 = time.time()
        tasks = [self._engine.translate(t) for t in texts]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if isinstance(r, Exception): result.errors += 1
        result.total_time_ms = (time.time() - t0) * 1000
        if result.total_texts: result.avg_latency_ms = result.total_time_ms / result.total_texts
        result.texts_per_second = result.total_texts / (result.total_time_ms / 1000)
        return result

    async def bench_cache(self, text: str, iterations: int = 100) -> BenchResult:
        """缓存性能测试"""
        result = BenchResult(name="cache", total_texts=iterations)
        t0 = time.time()
        for _ in range(iterations):
            r = await self._engine.translate(text)
            if r.model == "tm": result.cache_hits += 1
        result.total_time_ms = (time.time() - t0) * 1000
        return result
