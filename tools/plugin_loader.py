"""
Babel Plugin Loader — 插件加载器

管理 Babel 扩展插件。
"""

import importlib, inspect, logging, sys, os
from typing import Dict, List, Any, Type, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

class BabelPlugin:
    """Babel 插件基类"""
    name: str = "unnamed"; version: str = "0.1"
    description: str = ""; author: str = ""

    async def on_load(self, ctx): pass
    async def on_unload(self): pass
    async def on_translate_start(self, text: str, context: Dict): return text, context
    async def on_translate_end(self, source: str, translated: str, model: str): return translated
    async def on_inject(self, text: str, position: Dict): return text, position

    def get_info(self) -> Dict:
        return {"name":self.name,"version":self.version,"description":self.description,"author":self.author}


class PluginLoader:
    """插件加载器"""

    def __init__(self, plugins_dir: str = "/data/babel/plugins"):
        self._dir = Path(plugins_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._plugins: Dict[str, BabelPlugin] = {}
        self._hooks: Dict[str, List[callable]] = {"translate_start":[],"translate_end":[],"inject":[]}

    def discover(self) -> List[str]:
        found = []
        if str(self._dir) not in sys.path: sys.path.insert(0, str(self._dir))
        for f in self._dir.glob("*.py"):
            if f.name.startswith("_"): continue
            try:
                mod = importlib.import_module(f.stem)
                for name, obj in inspect.getmembers(mod, inspect.isclass):
                    if issubclass(obj, BabelPlugin) and obj != BabelPlugin:
                        found.append(f.stem)
                        logger.info(f"Plugin discovered: {f.stem}.{name}")
            except Exception as e: logger.warning(f"Plugin discover error: {f}: {e}")
        return found

    def load(self, name: str) -> Optional[BabelPlugin]:
        try:
            module = importlib.import_module(name)
            for n, obj in inspect.getmembers(module, inspect.isclass):
                if issubclass(obj, BabelPlugin) and obj != BabelPlugin:
                    plugin = obj(); self._plugins[plugin.name] = plugin
                    import asyncio; asyncio.create_task(plugin.on_load(None))
                    return plugin
        except Exception as e: logger.error(f"Plugin load error: {name}: {e}")
        return None

    def load_all(self):
        for name in self.discover(): self.load(name)

    def get(self, name: str) -> Optional[BabelPlugin]:
        return self._plugins.get(name)

    def list_all(self) -> List[Dict]:
        return [p.get_info() for p in self._plugins.values()]

    def get_count(self) -> int: return len(self._plugins)
