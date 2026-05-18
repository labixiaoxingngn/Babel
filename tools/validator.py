"""
Babel Validator — 翻译验证器

验证翻译结果的：
- 完整性
- 格式保留
- 一致性
- 长度比例
"""

import re, logging
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

@dataclass
class ValidationResult:
    is_valid: bool = True
    score: float = 1.0
    checks: List[Dict] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

class TranslationValidator:
    """翻译验证器"""

    def __init__(self, strict: bool = False):
        self._strict = strict; self._rules = self._init_rules()

    def _init_rules(self) -> List[Dict]:
        return [
            {"name":"not_empty","check":"_check_empty","weight":1.0,"critical":True},
            {"name":"length_ratio","check":"_check_length","weight":0.5,"critical":False},
            {"name":"format_preserved","check":"_check_formats","weight":0.8,"critical":True},
            {"name":"tags_preserved","check":"_check_tags","weight":0.5,"critical":False},
            {"name":"numbers_preserved","check":"_check_numbers","weight":0.5,"critical":False},
            {"name":"special_chars","check":"_check_special_chars","weight":0.3,"critical":False},
            {"name":"no_source_leak","check":"_check_no_source_leak","weight":0.7,"critical":False},
        ]

    def validate(self, source: str, translated: str, context: Dict = None) -> ValidationResult:
        result = ValidationResult(); total_weight = 0; weighted_score = 0

        for rule in self._rules:
            check_func = getattr(self, rule["check"])
            passed, message = check_func(source, translated)
            weight = rule["weight"]
            total_weight += weight
            if passed: weighted_score += weight

            result.checks.append({"rule": rule["name"], "passed": passed, "message": message})
            if not passed:
                if rule["critical"]: result.errors.append(message)
                else: result.warnings.append(message)

        result.score = weighted_score / max(1, total_weight)
        result.is_valid = result.score >= (0.7 if self._strict else 0.5)
        return result

    def _check_empty(self, source: str, translated: str) -> Tuple[bool, str]:
        if not translated.strip(): return False, "Translation is empty"
        return True, "OK"

    def _check_length(self, source: str, translated: str) -> Tuple[bool, str]:
        if not source: return True, "OK"
        ratio = len(translated) / max(1, len(source))
        if ratio < 0.1: return False, f"Translation too short ({ratio:.1%})"
        if ratio > 10: return False, f"Translation too long ({ratio:.1%})"
        return True, f"Ratio: {ratio:.1%}"

    def _check_formats(self, source: str, translated: str) -> Tuple[bool, str]:
        src_fmts = set(re.findall(r'%[dsfxX]|\{[0-9]+\}|\{[a-z_]+\}', source))
        trg_fmts = set(re.findall(r'%[dsfxX]|\{[0-9]+\}|\{[a-z_]+\}', translated))
        missing = src_fmts - trg_fmts
        if missing: return False, f"Missing format specifiers: {missing}"
        return True, "OK"

    def _check_tags(self, source: str, translated: str) -> Tuple[bool, str]:
        src_tags = set(re.findall(r'<[^>]+>', source))
        trg_tags = set(re.findall(r'<[^>]+>', translated))
        missing = src_tags - trg_tags
        if missing: return False, f"Missing tags: {missing}"
        return True, "OK"

    def _check_numbers(self, source: str, translated: str) -> Tuple[bool, str]:
        src_nums = set(re.findall(r'\d+', source))
        trg_nums = set(re.findall(r'\d+', translated))
        missing = src_nums - trg_nums
        if missing: return False, f"Missing numbers: {missing}"
        return True, "OK"

    def _check_special_chars(self, source: str, translated: str) -> Tuple[bool, str]:
        special = set('©®™°±×÷∞≈≠≤≥')
        src_special = special & set(source)
        trg_special = special & set(translated)
        missing = src_special - trg_special
        if missing: return False, f"Missing special chars: {missing}"
        return True, "OK"

    def _check_no_source_leak(self, source: str, translated: str) -> Tuple[bool, str]:
        source_words = set(re.findall(r'\b[a-zA-Z]{3,}\b', source))
        translated_words = set(re.findall(r'\b[a-zA-Z]{3,}\b', translated))
        leaked = source_words & translated_words
        common = {'the','and','for','are','but','not','you','all','can','had','her','was',
                   'one','our','out','has','have','some','new','now','its','may','any','who'}
        leaked = leaked - common
        if len(leaked) > 3: return False, f"Possible source leak: {list(leaked)[:5]}"
        return True, "OK"
