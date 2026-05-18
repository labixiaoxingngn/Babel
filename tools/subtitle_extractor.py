"""
Subtitle Extractor — 游戏字幕文件提取工具

从游戏文件中直接提取字幕文本（无需OCR）：
- UE4/UE5 .locres / .uasset 文本提取
- Unity .asset / TextAsset 提取
- RE Engine .msg 文件提取
- 通用 .srt / .ass 字幕文件解析
"""

import json, logging, struct, re, io
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from enum import Enum

logger = logging.getLogger(__name__)

class SubtitleFormat(Enum):
    UE4_LOCRES = "ue4_locres"; UE4_UASSET = "ue4_uasset"
    UNITY_TEXTASSET = "unity_textasset"; RE_MSG = "re_msg"
    SRT = "srt"; ASS = "ass"; VTT = "vtt"
    RAW_TEXT = "raw_text"; UNKNOWN = "unknown"

class SubtitleEntry:
    """字幕条目"""
    def __init__(self, key: str = "", source: str = "", translation: str = "",
                 context: str = "", file: str = ""):
        self.key = key; self.source = source; self.translation = translation
        self.context = context; self.file = file

class SubtitleExtractor:
    """字幕提取器"""

    def __init__(self):
        self._entries: List[SubtitleEntry] = []
        self._stats = {"files_processed": 0, "entries_found": 0, "formats": {}}

    def extract_from_directory(self, path: str, engine: str = "auto") -> List[SubtitleEntry]:
        """从目录中批量提取字幕"""
        dir_path = Path(path)
        extractors = {
            ".locres": self._extract_locres, ".uasset": self._extract_uasset,
            ".msg": self._extract_re_msg, ".srt": self._extract_srt,
            ".ass": self._extract_ass, ".vtt": self._extract_vtt,
            ".txt": self._extract_raw, ".csv": self._extract_raw,
        }
        for ext, func in extractors.items():
            for f in dir_path.rglob(f"*{ext}"):
                try:
                    entries = func(str(f))
                    self._entries.extend(entries)
                    self._stats["files_processed"] += 1
                    self._stats["entries_found"] += len(entries)
                    fmt = SubtitleFormat.UNKNOWN
                    for sf in SubtitleFormat:
                        if sf.value.endswith(ext.lstrip('.')):
                            fmt = sf; break
                    self._stats["formats"][fmt.value] = self._stats["formats"].get(fmt.value, 0) + 1
                except Exception as e:
                    logger.debug(f"Extract failed: {f}: {e}")
        return self._entries

    def _extract_locres(self, path: str) -> List[SubtitleEntry]:
        entries = []
        try:
            with open(path, 'rb') as f:
                data = f.read()
            # UE4 .locres: 简单 UTF-16 文本提取
            text = data.decode('utf-16-le', errors='ignore')
            for line in text.split('\n'):
                line = line.strip()
                if line and len(line) > 2:
                    entries.append(SubtitleEntry(source=line, file=path))
        except Exception: pass
        return entries

    def _extract_uasset(self, path: str) -> List[SubtitleEntry]:
        entries = []
        try:
            with open(path, 'rb') as f:
                data = f.read()
            text = data.decode('utf-8', errors='ignore')
            strings = re.findall(r'[\u0020-\u007E\u4e00-\u9fff\u3040-\u309F\u30A0-\u30FF]{3,}', text)
            for s in strings:
                entries.append(SubtitleEntry(source=s, file=path))
        except Exception: pass
        return entries

    def _extract_re_msg(self, path: str) -> List[SubtitleEntry]:
        entries = []
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line = line.strip()
                    if '=' in line:
                        key, _, value = line.partition('=')
                        entries.append(SubtitleEntry(key=key.strip(), source=value.strip().strip('"'), file=path))
        except Exception: pass
        return entries

    def _extract_srt(self, path: str) -> List[SubtitleEntry]:
        entries = []
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            blocks = re.split(r'\n\n+', content)
            for block in blocks:
                lines = block.strip().split('\n')
                if len(lines) >= 3:
                    text = ' '.join(lines[2:])
                    entries.append(SubtitleEntry(source=text, file=path))
        except Exception: pass
        return entries

    def _extract_ass(self, path: str) -> List[SubtitleEntry]:
        entries = []
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    if line.startswith('Dialogue:'):
                        parts = line.split(',', 9)
                        if len(parts) >= 10:
                            text = parts[9].strip()
                            text = re.sub(r'\{[^}]+\}', '', text)
                            if text: entries.append(SubtitleEntry(source=text, file=path))
        except Exception: pass
        return entries

    def _extract_vtt(self, path: str) -> List[SubtitleEntry]:
        return self._extract_srt(path)  # VTT 解析类似 SRT

    def _extract_raw(self, path: str) -> List[SubtitleEntry]:
        entries = []
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line = line.strip()
                    if line and len(line) > 2:
                        entries.append(SubtitleEntry(source=line, file=path))
        except Exception: pass
        return entries

    def get_entries(self) -> List[SubtitleEntry]: return self._entries
    def get_stats(self) -> Dict: return dict(self._stats)
    def clear(self): self._entries = []
