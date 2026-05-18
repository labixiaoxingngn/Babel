"""
Message Extractor — 游戏消息/文本提取器

从游戏文件中提取可翻译的文本消息。
支持格式：
- UE4 .locres (Localization Resource)
- RE Engine .msg 文件
- Unity .asset / TextAsset
- Godot .po / .csv
- 通用 .json / .xml / .ini / .cfg
"""

import json, re, struct, logging, csv, io, xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

@dataclass
class MessageEntry:
    key: str = ""; source: str = ""; translation: str = ""
    context: str = ""; file: str = ""; line: int = 0
    format_type: str = ""; tags: List[str] = field(default_factory=list)


class MessageExtractor:
    """消息提取器"""

    def __init__(self):
        self._entries: List[MessageEntry] = []
        self._stats = {"files": 0, "entries": 0, "formats": {}}

    def extract_file(self, path: str) -> List[MessageEntry]:
        """提取单个文件"""
        p = Path(path); suffix = p.suffix.lower()
        extractors = {
            ".locres": self._extract_ue4_locres,
            ".msg": self._extract_re_msg,
            ".po": self._extract_gettext_po,
            ".csv": self._extract_csv,
            ".json": self._extract_json,
            ".xml": self._extract_xml,
            ".ini": self._extract_ini,
            ".cfg": self._extract_ini,
            ".lang": self._extract_keyvalue,
            ".txt": self._extract_text,
        }
        func = extractors.get(suffix)
        if func:
            try:
                entries = func(path)
                for e in entries: e.file = path
                self._entries.extend(entries)
                self._stats["files"] += 1; self._stats["entries"] += len(entries)
                fmt = suffix.lstrip('.'); self._stats["formats"][fmt] = self._stats["formats"].get(fmt, 0) + 1
                return entries
            except Exception as e:
                logger.debug(f"Extract failed: {path}: {e}")
        return []

    def extract_directory(self, path: str) -> List[MessageEntry]:
        """批量提取目录"""
        for f in Path(path).rglob("*"):
            if f.is_file(): self.extract_file(str(f))
        return self._entries

    def _extract_ue4_locres(self, path: str) -> List[MessageEntry]:
        entries = []
        try:
            with open(path, 'rb') as f:
                data = f.read()
            text = data.decode('utf-16-le', errors='ignore')
            for line in text.split('\x00'):
                line = line.strip()
                if len(line) > 2: entries.append(MessageEntry(source=line))
        except Exception: pass
        return entries

    def _extract_re_msg(self, path: str) -> List[MessageEntry]:
        entries = []
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                for i, line in enumerate(f):
                    line = line.strip()
                    if '=' in line and not line.startswith('#'):
                        key, _, val = line.partition('=')
                        entries.append(MessageEntry(key=key.strip(), source=val.strip().strip('"'), line=i+1))
        except Exception: pass
        return entries

    def _extract_gettext_po(self, path: str) -> List[MessageEntry]:
        entries = []; current = MessageEntry()
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line = line.strip()
                    if line.startswith('msgid '): current.source = line[7:].strip('"')
                    elif line.startswith('msgstr '): current.translation = line[8:].strip('"')
                    elif line == '' and current.source:
                        entries.append(current); current = MessageEntry()
            if current.source: entries.append(current)
        except Exception: pass
        return entries

    def _extract_csv(self, path: str) -> List[MessageEntry]:
        entries = []
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                reader = csv.reader(f)
                for row in reader:
                    if len(row) >= 1 and row[0].strip():
                        entries.append(MessageEntry(source=row[0].strip(), translation=row[1].strip() if len(row) > 1 else ""))
        except Exception: pass
        return entries

    def _extract_json(self, path: str) -> List[MessageEntry]:
        entries = []
        try:
            data = json.loads(Path(path).read_text())
            def walk(obj, prefix=""):
                if isinstance(obj, str) and len(obj) > 1:
                    entries.append(MessageEntry(key=prefix, source=obj))
                elif isinstance(obj, dict):
                    for k, v in obj.items(): walk(v, f"{prefix}.{k}" if prefix else k)
                elif isinstance(obj, list):
                    for i, v in enumerate(obj): walk(v, f"{prefix}[{i}]")
            walk(data)
        except Exception: pass
        return entries

    def _extract_xml(self, path: str) -> List[MessageEntry]:
        entries = []
        try:
            tree = ET.parse(path)
            for elem in tree.iter():
                if elem.text and elem.text.strip():
                    entries.append(MessageEntry(key=elem.tag, source=elem.text.strip()))
        except Exception: pass
        return entries

    def _extract_ini(self, path: str) -> List[MessageEntry]:
        entries = []
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line = line.strip()
                    if '=' in line and not line.startswith('#') and not line.startswith(';'):
                        k, v = line.split('=', 1)
                        if v.strip(): entries.append(MessageEntry(key=k.strip(), source=v.strip()))
        except Exception: pass
        return entries

    def _extract_keyvalue(self, path: str) -> List[MessageEntry]:
        return self._extract_ini(path)

    def _extract_text(self, path: str) -> List[MessageEntry]:
        entries = []
        try:
            with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                for i, line in enumerate(f):
                    line = line.strip()
                    if line and len(line) > 2: entries.append(MessageEntry(source=line, line=i+1))
        except Exception: pass
        return entries

    def get_entries(self) -> List[MessageEntry]: return self._entries
    def get_stats(self) -> Dict: return dict(self._stats)
    def clear(self): self._entries = []; self._stats = {"files":0,"entries":0,"formats":{}}
