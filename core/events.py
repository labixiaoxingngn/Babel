"""Babel Core Events — 事件定义与常量"""
from enum import Enum; from dataclasses import dataclass; from typing import Dict, Any, Optional

class EventPriority(Enum): LOW=0; NORMAL=5; HIGH=10; CRITICAL=15

@dataclass
class BabelEvent:
    name: str; priority: EventPriority = EventPriority.NORMAL
    source: str = ""; data: Dict = None; timestamp: float = 0.0
    def __post_init__(self): self.data = self.data or {}

class EventBus:
    """全局事件总线"""
    def __init__(self):
        self._handlers: Dict[str, list] = {}; self._history: list = []
    def on(self, event: str, handler): self._handlers.setdefault(event,[]).append(handler)
    def emit(self, event: str, data: Dict = None, priority: EventPriority = EventPriority.NORMAL):
        import time; e = BabelEvent(name=event, priority=priority, data=data or {}, timestamp=time.time())
        self._history.append(e)
        for h in self._handlers.get(event,[]):
            try: h(e)
            except Exception: pass
    def get_history(self, event: str = None, limit: int = 50):
        items = self._history
        if event: items = [e for e in items if e.name == event]
        return items[-limit:]

# 常量
MAX_TEXT_LENGTH = 5000; MIN_TEXT_LENGTH = 2
SUPPORTED_SOURCE_LANGS = ["auto","en","ja","ko","ru","fr","de","es","pt","it","th","vi","ar","zh"]
SUPPORTED_TARGET_LANGS = ["zh","en","ja","ko"]
DEFAULT_TTS_VOICE = "narrator_female"
MAX_GLOSSARY_TERMS = 50000; MAX_CACHE_ENTRIES = 100000
