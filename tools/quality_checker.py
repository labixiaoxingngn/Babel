"""
Quality Checker — 翻译质量审查引擎

多维度翻译质量评分：完整性/流畅度/术语一致性/语境适配
"""

import re, logging
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class QualityReport:
    """质量报告"""
    score: float = 0.0                # 综合评分 [0-1]
    completeness: float = 1.0         # 完整性
    fluency: float = 1.0              # 流畅度
    terminology: float = 1.0          # 术语一致性
    context_fit: float = 1.0          # 语境适配
    issues: List[str] = None
    suggestions: List[str] = None

    def __post_init__(self):
        self.issues = self.issues or []
        self.suggestions = self.suggestions or []

class QualityChecker:
    """翻译质量审查器"""

    def __init__(self):
        self._min_translation_ratio = 0.3
        self._max_translation_ratio = 5.0
        self._game_terms: Dict[str, str] = {}

    def check(self, source: str, translated: str, context: str = "",
              location: str = "general") -> QualityReport:
        """检查翻译质量"""
        issues = []; suggestions = []
        completeness = self._check_completeness(source, translated)
        fluency = self._check_fluency(translated)
        terminology = self._check_terminology(source, translated)
        context_fit = self._check_context(translated, location)

        if completeness < 0.5:
            issues.append(f"翻译不完整（比例 {completeness:.2f}）")
        if fluency < 0.5:
            issues.append("翻译不流畅")
            suggestions.append("建议重新翻译以提高流畅度")
        if terminology < 0.5:
            issues.append("术语翻译不一致")

        score = completeness * 0.3 + fluency * 0.3 + terminology * 0.2 + context_fit * 0.2

        return QualityReport(score=score, completeness=completeness, fluency=fluency,
                              terminology=terminology, context_fit=context_fit,
                              issues=issues, suggestions=suggestions)

    def _check_completeness(self, source: str, translated: str) -> float:
        if not source or not translated: return 0.0
        ratio = len(translated) / max(1, len(source))
        if ratio < self._min_translation_ratio: return ratio / self._min_translation_ratio
        if ratio > self._max_translation_ratio: return self._max_translation_ratio / ratio
        return 1.0

    def _check_fluency(self, text: str) -> float:
        if not text: return 0.0
        # 检查中文流畅度
        has_chinese = bool(re.search(r'[\u4e00-\u9fff]', text))
        if has_chinese:
            score = 1.0
            if text.count('的的') > 0: score -= 0.1
            if text.count('了了') > 0: score -= 0.1
            if re.search(r'[a-zA-Z]{10,}', text): score -= 0.2  # 大段未翻译英文
            return max(0, score)
        return 0.8

    def _check_terminology(self, source: str, translated: str) -> float:
        if not self._game_terms: return 1.0
        # 检查术语是否按术语表翻译
        matches = 0; total = 0
        for term, expected in self._game_terms.items():
            if term in source:
                total += 1
                if expected in translated: matches += 1
        return matches / max(1, total)

    def _check_context(self, text: str, location: str) -> float:
        context_rules = {
            "menu": {"max_len": 20, "prefer_short": True},
            "hud": {"max_len": 10, "prefer_short": True},
            "dialog": {"max_len": 500, "prefer_short": False},
        }
        rules = context_rules.get(location, {})
        max_len = rules.get("max_len", 500)
        if len(text) > max_len: return 0.5
        return 1.0

    def set_terms(self, terms: Dict[str, str]):
        self._game_terms = terms
