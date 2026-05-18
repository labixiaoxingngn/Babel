"""
Text Processor — 文本处理工具集

处理游戏文本的各种操作：
- 编码检测与转换
- 特殊字符处理
- 文本清洗
- 格式化保留
- 字符串去重
- 文本分段
"""

import re, unicodedata, logging, hashlib, html
from typing import Dict, List, Tuple, Optional, Set
from dataclasses import dataclass
import chardet

logger = logging.getLogger(__name__)


class TextProcessor:
    """文本处理器"""

    # ── 编码检测与转换 ────────────────────────

    @staticmethod
    def detect_encoding(data: bytes) -> str:
        """检测文本编码"""
        result = chardet.detect(data)
        return result.get("encoding", "utf-8")

    @staticmethod
    def to_utf8(text: str, original_encoding: str = "auto") -> str:
        """转换为 UTF-8"""
        if original_encoding == "auto":
            return text
        try:
            return text.encode(original_encoding, errors='ignore').decode('utf-8', errors='ignore')
        except Exception:
            return text

    @staticmethod
    def normalize_unicode(text: str) -> str:
        """Unicode 规范化"""
        return unicodedata.normalize('NFKC', text)

    # ── 文本清洗 ──────────────────────────────

    @staticmethod
    def clean_game_text(text: str) -> str:
        """清洗游戏文本"""
        # 去除控制字符（保留换行）
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
        # 合并多个空格
        text = re.sub(r' +', ' ', text)
        # 合并多个换行
        text = re.sub(r'\n{3,}', '\n\n', text)
        # 去除首尾空白
        text = text.strip()
        return text

    @staticmethod
    def strip_tags(text: str) -> str:
        """去除 HTML/XML 标签"""
        return re.sub(r'<[^>]+>', '', text)

    @staticmethod
    def strip_color_codes(text: str) -> str:
        """去除颜色代码"""
        patterns = [
            r'<color[^>]*>', r'</color>',
            r'\[color=[^\]]*\]', r'\[/color\]',
            r'\#[0-9A-Fa-f]{6,8}',
        ]
        for p in patterns:
            text = re.sub(p, '', text)
        return text

    @staticmethod
    def strip_escape(text: str) -> str:
        """去除转义序列"""
        return text.replace('\\n', ' ').replace('\\r', ' ').replace('\\t', ' ')

    # ── 格式化保留 ────────────────────────────

    @staticmethod
    def extract_format_specifiers(text: str) -> Dict[str, str]:
        """提取格式化说明符"""
        patterns = {
            'printf': r'%[+-]?\d*\.?\d*[dsfxX]',
            'csharp': r'\{\d+\}',
            'python': r'\{[^}]*\}',
        }
        result = {}
        text = text
        for fmt_type, pattern in patterns.items():
            for m in re.finditer(pattern, text):
                placeholder = f"__FMT_{len(result)}__"
                result[placeholder] = m.group()
        return result

    @staticmethod
    def protect_formats(text: str) -> Tuple[str, Dict[str, str]]:
        """保护格式化说明符（翻译时不被破坏）"""
        protected = TextProcessor.extract_format_specifiers(text)
        result = text
        for placeholder, original in protected.items():
            result = result.replace(original, placeholder)
        return result, protected

    @staticmethod
    def restore_formats(text: str, protected: Dict[str, str]) -> str:
        """恢复格式化说明符"""
        for placeholder, original in protected.items():
            text = text.replace(placeholder, original)
        return text

    # ── 文本分段 ──────────────────────────────

    @staticmethod
    def split_sentences(text: str) -> List[str]:
        """分割句子"""
        return [s.strip() for s in re.split(r'[.!?。！？\n]+', text) if s.strip()]

    @staticmethod
    def split_paragraphs(text: str) -> List[str]:
        """分割段落"""
        return [p.strip() for p in re.split(r'\n\n+', text) if p.strip()]

    @staticmethod
    def chunk_text(text: str, max_chars: int = 500) -> List[str]:
        """将长文本分割为块"""
        if len(text) <= max_chars:
            return [text]
        chunks = []
        sentences = TextProcessor.split_sentences(text)
        current = ""
        for s in sentences:
            if len(current) + len(s) + 1 > max_chars and current:
                chunks.append(current); current = s
            else:
                current = (current + " " + s).strip() if current else s
        if current: chunks.append(current)
        return chunks

    # ── 字符串处理 ────────────────────────────

    @staticmethod
    def normalize_quotes(text: str) -> str:
        """规范化引号"""
        replacements = {
            '"': '"', '"': '"', ''': "'", ''': "'",
            '「': '"', '」': '"', '『': "'", '』': "'",
        }
        for old, new in replacements.items():
            text = text.replace(old, new)
        return text

    @staticmethod
    def hash_text(text: str) -> str:
        return hashlib.md5(text.encode('utf-8')).hexdigest()

    @staticmethod
    def similarity(a: str, b: str) -> float:
        """计算文本相似度"""
        from difflib import SequenceMatcher
        return SequenceMatcher(None, a.lower(), b.lower()).ratio()

    @staticmethod
    def deduplicate(texts: List[str], threshold: float = 0.9) -> List[str]:
        """去重相似文本"""
        result = []
        for t in texts:
            is_dup = False
            for r in result:
                if TextProcessor.similarity(t, r) >= threshold:
                    is_dup = True; break
            if not is_dup: result.append(t)
        return result

    # ── 游戏特定处理 ──────────────────────────

    @staticmethod
    def is_game_text(text: str) -> bool:
        """判断是否为游戏相关文本"""
        if len(text) < 2: return False
        if len(text) > 5000: return False
        # 排除纯代码
        if re.match(r'^[\s{}();=<>\[\]]+$', text): return False
        return True

    @staticmethod
    def extract_game_variables(text: str) -> List[str]:
        """提取游戏变量 {var} <var> [var]"""
        patterns = [r'\{(\w+)\}', r'<(\w+)>', r'\[(\w+)\]']
        vars_found = []
        for p in patterns:
            vars_found.extend(re.findall(p, text))
        return vars_found
