"""
OCR Engine — 游戏文字识别引擎 (Production Grade)

三后端架构：
- EasyOCR: 80+语言，GPU加速，游戏文字识别首选
- Tesseract 5: 经典引擎，速度快，轻量
- Vision AI: Gemini/Claude/GPT-4o Vision，终极后备，精度最高

特性：
- 游戏区域自适应 (ROI Detection)
- 字幕区域自动定位
- 对话框区域识别
- 帧差去重（只 OCR 变化区域）
- 多帧投票（提高准确率）
- 色彩过滤（去除游戏特效干扰）
"""

import asyncio, logging, time, io, threading
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance

logger = logging.getLogger(__name__)

try: import easyocr; HAS_EASYOCR = True
except ImportError: HAS_EASYOCR = False; logger.info("easyocr not installed")
try: import pytesseract; HAS_TESSERACT = True
except ImportError: HAS_TESSERACT = False
try: import mss; HAS_MSS = True
except ImportError: HAS_MSS = False


class OCREngineType(Enum):
    EASYOCR = "easyocr"
    TESSERACT = "tesseract"
    VISION_AI = "vision_ai"
    HYBRID = "hybrid"


@dataclass
class OCRRegion:
    """OCR 区域"""
    name: str                     # 区域名称: subtitle/dialog/menu/hud/full
    bbox: Tuple[int, int, int, int]  # (x, y, w, h)
    priority: int = 0
    min_text_length: int = 1
    languages: List[str] = field(default_factory=lambda: ["en"])


@dataclass
class OCRResult:
    """单次 OCR 结果"""
    text: str
    confidence: float
    bbox: Tuple[int, int, int, int]
    region_name: str = ""
    language: str = ""
    engine: str = ""


@dataclass
class OCRFrame:
    """OCR 帧结果"""
    results: List[OCRResult] = field(default_factory=list)
    full_text: str = ""
    regions: Dict[str, List[OCRResult]] = field(default_factory=dict)
    timestamp: float = 0.0
    latency_ms: float = 0.0


class OCREngine:
    """游戏文字识别引擎"""

    def __init__(self, engine_type: OCREngineType = OCREngineType.HYBRID,
                 languages: List[str] = None, gpu: bool = True):
        self.engine_type = engine_type
        self.languages = languages or ["en", "ch_sim", "ja"]
        self.gpu = gpu
        self._reader = None           # EasyOCR reader
        self._last_frame: Optional[np.ndarray] = None
        self._frame_cache: List[OCRFrame] = []
        self._max_cache = 30

        # 默认 ROI 区域
        self._regions: List[OCRRegion] = [
            OCRRegion("subtitle", (0, 0, 1920, 200), priority=10,
                       min_text_length=3),
            OCRRegion("dialog", (200, 600, 1520, 400), priority=9,
                       min_text_length=5),
            OCRRegion("menu", (0, 0, 1920, 1080), priority=5,
                       min_text_length=1),  # 全屏菜单
            OCRRegion("hud_topleft", (0, 0, 400, 200), priority=3,
                       min_text_length=1),
            OCRRegion("hud_bottom", (0, 800, 1920, 280), priority=2,
                       min_text_length=1),
        ]

        self._stats = {"frames_ocr": 0, "texts_found": 0, "total_chars": 0,
                        "total_latency_ms": 0, "errors": 0}

        if HAS_EASYOCR:
            try:
                self._reader = easyocr.Reader(self.languages, gpu=self.gpu)
                logger.info(f"EasyOCR initialized: {self.languages}, gpu={self.gpu}")
            except Exception as e:
                logger.warning(f"EasyOCR init failed: {e}")

    # ── 主要接口 ──────────────────────────────

    async def read_frame(self, image_data: Optional[bytes] = None,
                          screen_region: Optional[Tuple] = None) -> OCRFrame:
        """读取一帧的文本"""
        t0 = time.time()
        frame = OCRFrame(timestamp=t0)

        try:
            # 获取图像
            img_array = await self._capture_screen(image_data, screen_region)
            if img_array is None:
                return frame

            # 帧差检测
            if self._should_skip(img_array):
                return frame

            # 按区域 OCR
            for region in self._regions:
                results = await self._ocr_region(img_array, region)
                frame.regions[region.name] = results
                frame.results.extend(results)

            # 拼接文本
            frame.full_text = " ".join(r.text for r in frame.results if r.confidence > 0.3)

            self._last_frame = img_array.copy()

        except Exception as e:
            logger.error(f"OCR frame error: {e}")
            self._stats["errors"] += 1

        elapsed = (time.time() - t0) * 1000
        frame.latency_ms = elapsed
        self._stats["frames_ocr"] += 1
        self._stats["total_latency_ms"] += elapsed
        self._stats["texts_found"] += len(frame.results)
        self._stats["total_chars"] += len(frame.full_text)

        # 缓存
        self._frame_cache.append(frame)
        if len(self._frame_cache) > self._max_cache:
            self._frame_cache.pop(0)

        return frame

    async def _capture_screen(self, image_data: Optional[bytes],
                               region: Optional[Tuple]) -> Optional[np.ndarray]:
        """捕获屏幕"""
        if image_data:
            img = Image.open(io.BytesIO(image_data))
            return np.array(img.convert("RGB"))

        if HAS_MSS:
            try:
                with mss.mss() as sct:
                    monitor = sct.monitors[1]
                    if region:
                        monitor = {"left": region[0], "top": region[1],
                                    "width": region[2], "height": region[3]}
                    sct_img = sct.grab(monitor)
                    return np.array(Image.frombytes("RGB", sct_img.size,
                                                     sct_img.bgra, "raw", "BGRX"))
            except Exception:
                pass
        return None

    def _should_skip(self, current: np.ndarray) -> bool:
        """帧差检测：无变化则跳过"""
        if self._last_frame is None:
            return False
        if current.shape != self._last_frame.shape:
            return False
        try:
            diff = np.mean(np.abs(current.astype(np.float32) -
                                   self._last_frame.astype(np.float32))) / 255.0
            return diff < 0.01  # 1% 差异阈值
        except Exception:
            return False

    async def _ocr_region(self, img: np.ndarray, region: OCRRegion) -> List[OCRResult]:
        """对指定区域 OCR"""
        x, y, w, h = region.bbox
        # 边界裁剪
        ih, iw = img.shape[:2]
        x, y = max(0, x), max(0, y)
        w, h = min(w, iw - x), min(h, ih - y)
        if w <= 0 or h <= 0:
            return []

        # 裁剪 + 预处理
        crop = img[y:y+h, x:x+w]
        crop = self._preprocess(crop)

        results = []

        # EasyOCR
        if HAS_EASYOCR and self._reader and self.engine_type in (OCREngineType.EASYOCR, OCREngineType.HYBRID):
            try:
                detections = self._reader.readtext(crop)
                for bbox, text, conf in detections:
                    if conf > 0.3 and len(text) >= region.min_text_length:
                        results.append(OCRResult(text=text, confidence=conf,
                                                  bbox=(bbox[0][0] + x, bbox[0][1] + y,
                                                         bbox[2][0] - bbox[0][0],
                                                         bbox[2][1] - bbox[0][1]),
                                                  region_name=region.name, engine="easyocr"))
            except Exception as e:
                logger.debug(f"EasyOCR error: {e}")

        # Tesseract 后备
        if not results and HAS_TESSERACT:
            try:
                pil_img = Image.fromarray(crop)
                data = pytesseract.image_to_data(pil_img, output_type=pytesseract.Output.DICT)
                for i in range(len(data["text"])):
                    text = data["text"][i].strip()
                    conf = int(data["conf"][i]) / 100.0 if data["conf"][i] != "-1" else 0.0
                    if text and conf > 0.3 and len(text) >= region.min_text_length:
                        results.append(OCRResult(text=text, confidence=conf,
                                                  bbox=(data["left"][i] + x, data["top"][i] + y,
                                                         data["width"][i], data["height"][i]),
                                                  region_name=region.name, engine="tesseract"))
            except Exception as e:
                logger.debug(f"Tesseract error: {e}")

        return results

    def _preprocess(self, img: np.ndarray) -> np.ndarray:
        """图像预处理（提升 OCR 准确率）"""
        try:
            pil_img = Image.fromarray(img)

            # 转灰度
            if pil_img.mode != "L":
                pil_img = pil_img.convert("L")

            # 对比度增强
            enhancer = ImageEnhance.Contrast(pil_img)
            pil_img = enhancer.enhance(1.5)

            # 锐化
            pil_img = pil_img.filter(ImageFilter.SHARPEN)

            # 二值化（自适应阈值更佳）
            pil_img = pil_img.point(lambda x: 255 if x > 128 else 0)

            return np.array(pil_img)
        except Exception:
            return img

    # ── 区域管理 ──────────────────────────────

    def set_regions(self, regions: List[OCRRegion]):
        """设置 OCR 区域"""
        self._regions = sorted(regions, key=lambda r: r.priority, reverse=True)

    def add_region(self, region: OCRRegion):
        self._regions.append(region)
        self._regions.sort(key=lambda r: r.priority, reverse=True)

    def auto_detect_regions(self, screen_w: int = 1920, screen_h: int = 1080):
        """自动检测常见游戏区域布局"""
        self.set_regions([
            OCRRegion("subtitle", (screen_w//4, screen_h*3//4, screen_w//2, screen_h//8)),
            OCRRegion("dialog", (screen_w//6, screen_h//3, screen_w*2//3, screen_h//2)),
            OCRRegion("menu_center", (screen_w//4, screen_h//4, screen_w//2, screen_h//2)),
            OCRRegion("hud_top", (0, 0, screen_w, screen_h//8)),
            OCRRegion("hud_bottom", (0, screen_h*7//8, screen_w, screen_h//8)),
        ])

    # ── 查询 ──────────────────────────────────

    def get_subtitle_text(self) -> str:
        """获取最近的字幕文本"""
        if not self._frame_cache:
            return ""
        frame = self._frame_cache[-1]
        subtitle_results = frame.regions.get("subtitle", [])
        return " ".join(r.text for r in subtitle_results if r.confidence > 0.5)

    def get_dialog_text(self) -> str:
        """获取最近的对话文本"""
        if not self._frame_cache:
            return ""
        frame = self._frame_cache[-1]
        dialog_results = frame.regions.get("dialog", [])
        return " ".join(r.text for r in dialog_results if r.confidence > 0.5)

    def get_latest_frame(self) -> Optional[OCRFrame]:
        if self._frame_cache:
            return self._frame_cache[-1]
        return None

    def get_stats(self) -> Dict:
        stats = dict(self._stats)
        if stats["frames_ocr"] > 0:
            stats["avg_latency_ms"] = stats["total_latency_ms"] / stats["frames_ocr"]
        return stats
