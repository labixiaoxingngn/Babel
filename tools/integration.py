"""
Babel Integration — 外部工具集成模块

管理所有外部工具的接口：
- OBS Studio: 录制翻译过程
- Discord: 实时翻译推送到 Discord
- 剪贴板: 监控剪贴板自动翻译
- HTTP Webhook: 翻译结果回调
- 文件监控: 监控字幕文件变化
"""

import asyncio, json, logging, time, threading, subprocess
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class IntegrationConfig:
    name: str; enabled: bool = True
    config: Dict[str, Any] = field(default_factory=dict)


class ClipboardMonitor:
    """剪贴板监控：检测到外文文本自动翻译"""

    def __init__(self, callback: Callable = None):
        self._callback = callback
        self._last_text: str = ""
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._interval = 0.5

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False

    def _loop(self):
        while self._running:
            try:
                import pyperclip
                text = pyperclip.paste()
                if text and text != self._last_text and len(text) > 2:
                    self._last_text = text
                    if self._callback:
                        self._callback(text)
            except ImportError:
                logger.info("pyperclip not installed"); break
            except Exception as e:
                logger.error(f"Clipboard error: {e}")
            time.sleep(self._interval)


class FileWatcher:
    """文件监控：检测字幕文件变化"""

    def __init__(self, watch_dir: str, patterns: List[str] = None,
                 callback: Callable = None):
        self._watch_dir = Path(watch_dir)
        self._patterns = patterns or ["*.srt", "*.ass", "*.txt"]
        self._callback = callback
        self._known_files: Dict[str, float] = {}  # path → mtime
        self._running = False

    def start(self):
        self._running = True
        self._scan_initial()

    def stop(self):
        self._running = False

    def _scan_initial(self):
        for pattern in self._patterns:
            for f in self._watch_dir.rglob(pattern):
                self._known_files[str(f)] = f.stat().st_mtime

    async def poll(self):
        """检查文件变化"""
        new_files = []
        for pattern in self._patterns:
            for f in self._watch_dir.rglob(pattern):
                key = str(f)
                mtime = f.stat().st_mtime
                if key not in self._known_files or mtime > self._known_files[key]:
                    self._known_files[key] = mtime
                    new_files.append(key)
        return new_files


class WebhookNotifier:
    """Webhook 通知：翻译完成回调"""

    def __init__(self, url: str):
        self._url = url

    async def notify(self, source: str, translated: str, metadata: Dict = None):
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                await session.post(self._url, json={
                    "source": source, "translated": translated,
                    "metadata": metadata or {}, "timestamp": time.time()
                })
        except ImportError:
            logger.info("aiohttp not installed")


class BabelIntegrations:
    """集成管理器"""

    def __init__(self):
        self._integrations: Dict[str, Any] = {}
        self._clipboard: Optional[ClipboardMonitor] = None
        self._file_watcher: Optional[FileWatcher] = None

    def enable_clipboard(self, on_translate: Callable):
        self._clipboard = ClipboardMonitor(on_translate)
        self._clipboard.start()

    def enable_file_watch(self, directory: str, on_new_file: Callable):
        self._file_watcher = FileWatcher(directory, callback=on_new_file)
        self._file_watcher.start()

    def enable_webhook(self, url: str) -> WebhookNotifier:
        notifier = WebhookNotifier(url)
        self._integrations["webhook"] = notifier
        return notifier

    async def notify_all(self, source: str, translated: str, metadata: Dict = None):
        for name, integration in self._integrations.items():
            if hasattr(integration, 'notify'):
                try:
                    await integration.notify(source, translated, metadata)
                except Exception as e:
                    logger.error(f"{name} notify error: {e}")

    def stop_all(self):
        if self._clipboard: self._clipboard.stop()
        if self._file_watcher: self._file_watcher.stop()
