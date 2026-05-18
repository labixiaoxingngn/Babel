"""
Report Generator — 翻译报告生成器

生成格式化的翻译报告：
- JSON 格式
- Markdown 格式
- HTML 格式
- 统计摘要
"""

import json, time, logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class TranslationReport:
    """翻译报告"""
    game_name: str = ""
    source_lang: str = "auto"
    target_lang: str = "zh"
    total_texts: int = 0
    translated_texts: int = 0
    cached_texts: int = 0
    total_tokens: int = 0
    avg_confidence: float = 0.0
    models_used: Dict[str, int] = field(default_factory=dict)
    errors: int = 0
    duration_seconds: float = 0.0
    entries: List[Dict] = field(default_factory=list)
    generated_at: str = ""

    def to_dict(self) -> Dict:
        return {
            "game": self.game_name, "language": f"{self.source_lang}→{self.target_lang}",
            "stats": {"total": self.total_texts, "translated": self.translated_texts,
                       "cached": self.cached_texts, "tokens": self.total_tokens,
                       "avg_confidence": self.avg_confidence, "errors": self.errors,
                       "duration_s": self.duration_seconds},
            "models": self.models_used, "entries": self.entries,
            "generated_at": self.generated_at,
        }


class ReportGenerator:
    """报告生成器"""

    def __init__(self, output_dir: str = "/data/babel/output/reports"):
        self._dir = Path(output_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._entries: List[Dict] = []
        self._stats = {"texts": 0, "tokens": 0, "errors": 0, "cached": 0}
        self._model_counts: Dict[str, int] = {}
        self._start_time = time.time()

    def add_entry(self, source: str, translated: str, model: str = "",
                   confidence: float = 0.0, cached: bool = False, location: str = ""):
        self._entries.append({"source": source, "translated": translated,
                               "model": model, "confidence": confidence,
                               "cached": cached, "location": location})
        self._stats["texts"] += 1
        if cached: self._stats["cached"] += 1
        if model:
            self._model_counts[model] = self._model_counts.get(model, 0) + 1

    def add_error(self, source: str, error: str):
        self._entries.append({"source": source, "error": error})
        self._stats["errors"] += 1

    def generate(self, game_name: str = "", source_lang: str = "auto",
                  target_lang: str = "zh") -> TranslationReport:
        confidences = [e.get("confidence", 0) for e in self._entries if "confidence" in e]
        return TranslationReport(
            game_name=game_name, source_lang=source_lang, target_lang=target_lang,
            total_texts=self._stats["texts"], translated_texts=self._stats["texts"] - self._stats["errors"],
            cached_texts=self._stats["cached"], total_tokens=self._stats["tokens"],
            avg_confidence=sum(confidences) / max(1, len(confidences)),
            models_used=self._model_counts, errors=self._stats["errors"],
            duration_seconds=time.time() - self._start_time,
            entries=self._entries,
            generated_at=datetime.now().isoformat(),
        )

    def save_json(self, report: TranslationReport, filename: str = "") -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self._dir / (filename or f"report_{ts}.json")
        path.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
        return str(path)

    def save_markdown(self, report: TranslationReport, filename: str = "") -> str:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self._dir / (filename or f"report_{ts}.md")
        lines = [f"# Babel 翻译报告 — {report.game_name or 'Unknown'}",
                 f"**语言**: {report.source_lang} → {report.target_lang}",
                 f"**生成时间**: {report.generated_at}", "",
                 f"## 统计", f"- 总文本: {report.total_texts}",
                 f"- 已翻译: {report.translated_texts}",
                 f"- 缓存命中: {report.cached_texts}",
                 f"- Token消耗: {report.total_tokens}",
                 f"- 平均置信度: {report.avg_confidence:.2f}",
                 f"- 错误: {report.errors}", "",
                 f"## 使用模型"]
        for model, count in report.models_used.items():
            lines.append(f"- {model}: {count} 次")
        path.write_text("\n".join(lines))
        return str(path)
