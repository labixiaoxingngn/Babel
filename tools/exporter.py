"""
Babel Exporter — 翻译结果导出器

导出格式：
- JSON
- CSV
- Excel (.xlsx)
- SRT 字幕
- ASS 字幕
- Bilingual TXT
"""

import json, csv, logging, time
from typing import Dict, List, Optional
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)


class BabelExporter:
    """翻译结果导出器"""

    def __init__(self, output_dir: str = "/data/babel/output/exports"):
        self._dir = Path(output_dir); self._dir.mkdir(parents=True, exist_ok=True)

    def to_json(self, entries: List[Dict], filename: str = "", pretty: bool = True) -> str:
        name = filename or f"translation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        path = self._dir / name
        path.write_text(json.dumps(entries, ensure_ascii=False, indent=2 if pretty else None))
        return str(path)

    def to_csv(self, entries: List[Dict], filename: str = "") -> str:
        name = filename or f"translation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        path = self._dir / name
        if entries:
            with open(path, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f, fieldnames=entries[0].keys())
                writer.writeheader(); writer.writerows(entries)
        return str(path)

    def to_srt(self, entries: List[Dict], filename: str = "") -> str:
        """导出 SRT 字幕"""
        name = filename or f"subtitles_{datetime.now().strftime('%Y%m%d_%H%M%S')}.srt"
        path = self._dir / name
        lines = []
        for i, entry in enumerate(entries):
            lines.append(str(i + 1))
            start = entry.get('start_time', '00:00:00,000')
            end = entry.get('end_time', '00:00:05,000')
            lines.append(f"{start} --> {end}")
            translated = entry.get('translated', entry.get('source', ''))
            lines.append(translated); lines.append("")
        path.write_text('\n'.join(lines))
        return str(path)

    def to_bilingual_txt(self, entries: List[Dict], filename: str = "") -> str:
        """导出双语对照文本"""
        name = filename or f"bilingual_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        path = self._dir / name
        lines = []
        for e in entries:
            lines.append(f"[原文] {e.get('source','')}")
            lines.append(f"[译文] {e.get('translated','')}")
            if e.get('context'): lines.append(f"[语境] {e['context']}")
            lines.append("---")
        path.write_text('\n'.join(lines))
        return str(path)

    def to_glossary(self, terms: Dict[str, str], filename: str = "") -> str:
        """导出术语表"""
        name = filename or f"glossary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        path = self._dir / name
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f); writer.writerow(["Source", "Translation"])
            for k, v in terms.items(): writer.writerow([k, v])
        return str(path)

    def export_all(self, entries: List[Dict], terms: Dict[str, str] = None,
                    base_name: str = "") -> Dict[str, str]:
        """一次导出所有格式"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        prefix = base_name or f"export_{timestamp}"
        results = {}
        results['json'] = self.to_json(entries, f"{prefix}.json")
        results['csv'] = self.to_csv(entries, f"{prefix}.csv")
        results['srt'] = self.to_srt(entries, f"{prefix}.srt")
        results['txt'] = self.to_bilingual_txt(entries, f"{prefix}.txt")
        if terms: results['glossary'] = self.to_glossary(terms, f"{prefix}_glossary.csv")
        return results
