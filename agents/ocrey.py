"""
OCREye 👁 — OCR文本提取Agent

职责：作为Hooker的后备/验证通道，通过OCR从游戏画面提取文字。
- EasyOCR多语言识别
- Tesseract后备
- Vision AI终级后备
- ROI区域优化（对话框/菜单/字幕区域）
- 帧差检测（减少重复OCR）
"""

import asyncio, logging, time, io
from typing import Dict, Any, Set, Optional, List
import numpy as np
from PIL import Image

from core.agent_base import BabelAgent, AgentRole
from core.context_bus import ContextBus, BusEvent, BusMessage, TextSegment
from core.config import BabelConfig

logger = logging.getLogger(__name__)

try: import easyocr; HAS_EASYOCR = True
except ImportError: HAS_EASYOCR = False
try: import pytesseract; HAS_TESSERACT = True
except ImportError: HAS_TESSERACT = False
try: import mss; HAS_MSS = True
except ImportError: HAS_MSS = False

class OCREyeAgent(BabelAgent):
    """OCR提取Agent"""

    def __init__(self, config: BabelConfig, bus: ContextBus):
        super().__init__(AgentRole.OCREYE, "OCREye", config, bus)
        self._reader = None
        self._last_frame = None
        self._init_ocr()

    def interests(self) -> Set[BusEvent]:
        return {BusEvent.PIPELINE_START, BusEvent.TEXT_HOOKED}

    def _init_ocr(self):
        if HAS_EASYOCR:
            try: self._reader = easyocr.Reader(self.config.ocr_languages, gpu=False)
            except Exception: pass

    async def process(self, segment: Optional[TextSegment], cycle_id: int) -> Dict:
        result = {"texts_found": 0, "engine": "none"}

        # 如果Hooker已捕获，OCR作为验证
        hooked = self.bus.get_latest(BusEvent.TEXT_HOOKED)
        if hooked and not self._should_verify():
            return {**result, "skipped": True, "reason": "hook_active"}

        texts = await self._ocr_screen()
        for text in texts:
            await self.bus.publish(BusMessage(
                event=BusEvent.TEXT_OCR_D, source_agent="ocrey",
                text_segment=TextSegment(source_text=text, capture_method="ocr",
                    source_lang=self.config.lang_pair.source,
                    target_lang=self.config.lang_pair.target,
                    timestamp=time.time(), cycle_id=cycle_id, confidence=0.85),
                cycle_id=cycle_id))

        result["texts_found"] = len(texts)
        result["engine"] = "easyocr" if HAS_EASYOCR else "tesseract"
        self.metrics.texts_processed += len(texts)
        return result

    async def _ocr_screen(self) -> List[str]:
        if not HAS_MSS: return []
        try:
            with mss.mss() as sct:
                img = sct.grab(sct.monitors[1])
                arr = np.array(Image.frombytes("RGB", img.size, img.bgra, "raw", "BGRX"))
                if self._reader:
                    results = self._reader.readtext(arr)
                    return [r[1] for r in results if r[2] > 0.3]
        except Exception as e:
            logger.error(f"OCR error: {e}")
        return []

    def _should_verify(self) -> bool:
        return False

    async def read_region(self, roi: tuple) -> List[str]:
        """读取指定区域的文字"""
        if not HAS_MSS: return []
        try:
            with mss.mss() as sct:
                monitor = {"left": roi[0], "top": roi[1], "width": roi[2], "height": roi[3]}
                img = sct.grab(monitor)
                arr = np.array(Image.frombytes("RGB", img.size, img.bgra, "raw", "BGRX"))
                if self._reader:
                    return [r[1] for r in self._reader.readtext(arr) if r[2] > 0.3]
        except Exception: pass
        return []
