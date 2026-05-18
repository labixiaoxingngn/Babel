"""
Babel Network — 网络相关工具

- HTTP API 客户端
- 代理支持
- 重试策略
"""

import asyncio, logging, time
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class HTTPClient:
    """异步 HTTP 客户端"""
    def __init__(self, base_url: str = "", timeout: float = 30, max_retries: int = 3):
        self._base = base_url; self._timeout = timeout; self._max_retries = max_retries
        self._session = None

    async def _get_session(self):
        if self._session is None:
            try:
                import aiohttp
                self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self._timeout))
            except ImportError: pass
        return self._session

    async def get(self, path: str, params: Dict = None) -> Dict:
        for attempt in range(self._max_retries):
            try:
                session = await self._get_session()
                if session:
                    async with session.get(f"{self._base}{path}", params=params) as resp:
                        return await resp.json()
            except Exception as e:
                if attempt == self._max_retries - 1: raise
                await asyncio.sleep(2 ** attempt)
        return {}

    async def post(self, path: str, data: Dict = None, json_data: Dict = None) -> Dict:
        for attempt in range(self._max_retries):
            try:
                session = await self._get_session()
                if session:
                    async with session.post(f"{self._base}{path}", data=data, json=json_data) as resp:
                        return await resp.json()
            except Exception as e:
                if attempt == self._max_retries - 1: raise
                await asyncio.sleep(2 ** attempt)
        return {}

    async def close(self):
        if self._session:
            await self._session.close(); self._session = None


class ProxyManager:
    """代理管理器"""
    def __init__(self):
        self._proxies: list = []
        self._current = 0

    def add(self, url: str): self._proxies.append(url)
    def remove(self, url: str):
        if url in self._proxies: self._proxies.remove(url)
    def next(self) -> Optional[str]:
        if not self._proxies: return None
        proxy = self._proxies[self._current]; self._current = (self._current + 1) % len(self._proxies)
        return proxy
    def count(self) -> int: return len(self._proxies)


class RetryHandler:
    """重试处理器"""
    def __init__(self, max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 30.0):
        self._max = max_retries; self._base = base_delay; self._max_delay = max_delay
        self._stats = {"total": 0, "retried": 0, "failed": 0}

    async def execute(self, func, *args, **kwargs):
        self._stats["total"] += 1
        for attempt in range(self._max + 1):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                if attempt == self._max:
                    self._stats["failed"] += 1; raise
                self._stats["retried"] += 1
                delay = min(self._base * (2 ** attempt), self._max_delay)
                logger.warning(f"Retry {attempt+1}/{self._max} in {delay:.1f}s: {e}")
                await asyncio.sleep(delay)
