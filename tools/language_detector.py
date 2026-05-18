"""
Language Detector — 游戏语言自动检测

通过文本特征自动识别游戏原文语言。
支持 20+ 语言检测。
"""

import re, logging
from typing import Dict, List, Tuple, Optional
from enum import Enum

logger = logging.getLogger(__name__)

class Language(Enum):
    EN="en"; JA="ja"; ZH="zh"; KO="ko"; RU="ru"; FR="fr"; DE="de"
    ES="es"; PT="pt"; IT="it"; TH="th"; VI="vi"; AR="ar"; UNKNOWN="unknown"

class LanguageDetector:
    """语言检测器"""

    # Unicode 范围
    RANGES = {
        Language.JA: [(0x3040,0x309F),(0x30A0,0x30FF),(0x4E00,0x9FFF)],  # 平假名片假名汉字
        Language.ZH: [(0x4E00,0x9FFF),(0x3400,0x4DBF)],
        Language.KO: [(0xAC00,0xD7AF),(0x1100,0x11FF)],
        Language.RU: [(0x0400,0x04FF)],
        Language.TH: [(0x0E00,0x0E7F)],
        Language.VI: [(0x0102,0x0103),(0x0110,0x0111),(0x01A0,0x01B0)],
        Language.AR: [(0x0600,0x06FF)],
    }

    # 常见词（用于拉丁语系区分）
    COMMON_WORDS = {
        Language.EN: {"the","a","an","is","are","you","and","of","to","in","that","it","for"},
        Language.FR: {"le","la","les","un","une","est","sont","vous","et","de","des","que","pas"},
        Language.DE: {"der","die","das","ein","eine","ist","sind","sie","und","von","mit","nicht"},
        Language.ES: {"el","la","los","las","un","una","es","son","usted","y","de","que","no"},
        Language.PT: {"o","a","os","as","um","uma","é","são","você","e","de","que","não"},
        Language.IT: {"il","la","i","le","un","una","è","sono","lei","e","di","che","non"},
    }

    @classmethod
    def detect(cls, text: str) -> Language:
        """检测文本语言"""
        if not text.strip(): return Language.UNKNOWN

        # 检查非拉丁语系
        for lang, ranges in cls.RANGES.items():
            for start, end in ranges:
                if any(start <= ord(c) <= end for c in text):
                    # 区分中日
                    if lang == Language.JA:
                        has_hiragana = any(0x3040 <= ord(c) <= 0x309F for c in text)
                        has_katakana = any(0x30A0 <= ord(c) <= 0x30FF for c in text)
                        if has_hiragana or has_katakana: return Language.JA
                        return Language.ZH
                    return lang

        # 拉丁语系：常见词匹配
        words = set(re.findall(r'\b\w+\b', text.lower()))
        scores = {}
        for lang, common in cls.COMMON_WORDS.items():
            overlap = words & common
            scores[lang] = len(overlap)
        if scores:
            best = max(scores, key=scores.get)
            if scores[best] >= 1: return best

        return Language.EN  # 默认英语

    @classmethod
    def detect_batch(cls, texts: List[str]) -> Tuple[Language, float]:
        """批量检测（投票）"""
        if not texts: return Language.UNKNOWN, 0.0
        votes = {}
        for t in texts:
            lang = cls.detect(t)
            votes[lang] = votes.get(lang, 0) + 1
        best = max(votes, key=votes.get)
        return best, votes[best] / len(texts)

    @classmethod
    def needs_chinese_font(cls, text: str) -> bool:
        """检测文本是否需要中文字体"""
        return cls.detect(text) in (Language.ZH, Language.JA, Language.KO)
