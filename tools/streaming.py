"""
Babel Streaming — 实时翻译流引擎

支持：
- WebSocket 实时推送翻译结果
- SSE (Server-Sent Events) 流
- 翻译事件回调链
- 批量翻译队列
"""

import asyncio, json, logging, time, queue
from typing import Dict, Any, List, Optional, Callable, AsyncIterator
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class StreamEvent(Enum):
    TEXT_CAPTURED = "text_captured"
    TRANSLATION_STARTED = "translation_started"
    TRANSLATION_COMPLETE = "translation_complete"
    TEXT_INJECTED = "text_injected"
    ERROR = "error"


@dataclass
class StreamMessage:
    event: StreamEvent
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


class TranslationStream:
    """翻译流"""

    def __init__(self, max_queue_size: int = 1000):
        self._queue: asyncio.Queue = asyncio.Queue(maxsize=max_queue_size)
        self._subscribers: List[Callable] = []
        self._history: List[StreamMessage] = []
        self._max_history = 100
        self._stats = {"messages": 0, "errors": 0, "subscribers": 0}

    async def push(self, event: StreamEvent, data: Dict = None):
        msg = StreamMessage(event=event, data=data or {})
        self._queue.put_nowait(msg)
        self._history.append(msg)
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]
        self._stats["messages"] += 1

        for subscriber in self._subscribers:
            try:
                if asyncio.iscoroutinefunction(subscriber):
                    await subscriber(msg)
                else:
                    subscriber(msg)
            except Exception as e:
                self._stats["errors"] += 1
                logger.error(f"Stream subscriber error: {e}")

    async def read(self) -> StreamMessage:
        return await self._queue.get()

    def subscribe(self, callback: Callable):
        self._subscribers.append(callback)
        self._stats["subscribers"] = len(self._subscribers)

    def get_history(self, limit: int = 20) -> List[StreamMessage]:
        return self._history[-limit:]

    def get_stats(self) -> Dict:
        return {**self._stats, "queue_size": self._queue.qsize()}


class StreamingTranslator:
    """流式翻译器"""

    def __init__(self, engine=None):
        self._engine = engine
        self._stream = TranslationStream()
        self._running = False

    async def start(self):
        self._running = True

    async def stop(self):
        self._running = False

    async def translate_and_stream(self, text: str, context: Dict = None):
        await self._stream.push(StreamEvent.TRANSLATION_STARTED,
                                 {"text": text, "context": context})
        try:
            result = await self._engine.translate(text, context=context or {})
            await self._stream.push(StreamEvent.TRANSLATION_COMPLETE, {
                "source": text, "translated": result.text,
                "model": result.model, "confidence": result.confidence,
            })
            return result
        except Exception as e:
            await self._stream.push(StreamEvent.ERROR, {"text": text, "error": str(e)})
            raise

    def on_event(self, event: StreamEvent, callback: Callable):
        async def handler(msg):
            if msg.event == event:
                callback(msg.data)
        self._stream.subscribe(handler)

    def get_stream(self) -> TranslationStream:
        return self._stream
