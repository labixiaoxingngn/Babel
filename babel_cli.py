#!/usr/bin/env python3
"""
Babel CLI — 命令行接口 (Extended)

用法:
    babel translate "Hello World" --source en --target zh
    babel batch file.txt
    babel attach "Game Window" --tts --overlay
    babel detach
    babel status
    babel glossary add "HP" "生命值" --game "Elden Ring"
    babel glossary search "HP"
    babel games list
    babel games add "My Game" --engine UE5
    babel detect "こんにちは"
    babel serve --port 8004
    babel dub "你好世界" --voice heroine_female
"""

import argparse, asyncio, sys, json, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from core.config import BabelConfig, LangPair
from core.context_bus import ContextBus
from core.orchestrator import BabelOrchestrator
from agents.translator import TranslatorAgent
from agents.glossary import GlossaryAgent
from translate.engine import TranslateEngine, TranslateStrategy
from tts.engine import TTSEngine
from tools.language_detector import LanguageDetector
from tools.game_db import GameDatabase


class BabelCLI:
    def __init__(self):
        self._engine = TranslateEngine()
        self._tts = TTSEngine()
        self._game_db = GameDatabase()
        self._orchestrator = None; self._bus = None; self._config = None
        self._glossary = None

    async def cmd_translate(self, args):
        t0 = time.time()
        result = await self._engine.translate(args.text, args.source, args.target,
                                               {"location": args.location, "game_state": args.state})
        elapsed = (time.time() - t0) * 1000
        print(f" 原文: {args.text}")
        print(f" 译文: {result.text}")
        print(f" 模型: {result.model} | 置信度: {result.confidence:.2f} | {elapsed:.0f}ms")

    async def cmd_batch(self, args):
        path = Path(args.file)
        if not path.exists(): print(f"文件不存在: {args.file}"); return
        lines = [l.strip() for l in path.read_text().split('\n') if l.strip()]
        print(f"批量翻译 {len(lines)} 行...")
        for i, line in enumerate(lines):
            result = await self._engine.translate(line, args.source, args.target)
            print(f" [{i+1}/{len(lines)}] {line[:50]} → {result.text[:50]}")
        print("完成.")

    async def cmd_attach(self, args):
        from core.config import BabelConfig; from core.context_bus import ContextBus
        from core.orchestrator import BabelOrchestrator
        from agents.hooker import HookerAgent; from agents.ocrey import OCREyeAgent
        from agents.parser import ParserAgent; from agents.glossary import GlossaryAgent
        from agents.translator import TranslatorAgent; from agents.injector import InjectorAgent
        from agents.dubber import DubberAgent

        self._config = BabelConfig(hook_target=args.game, tts_enabled=not args.no_tts)
        self._bus = ContextBus(); self._orchestrator = BabelOrchestrator(self._config, self._bus)
        for cls in [HookerAgent, OCREyeAgent, ParserAgent, GlossaryAgent,
                     TranslatorAgent, InjectorAgent, DubberAgent]:
            a = cls(self._config, self._bus); self._orchestrator.register(a); await a.activate()
            if isinstance(a, GlossaryAgent): self._glossary = a
        self._orchestrator._running = True
        print(f"🗼 Babel attached: {args.game}")
        print(f"   7 agents active. Ctrl+C to detach.")
        try:
            while True: await asyncio.sleep(1)
        except KeyboardInterrupt:
            await self._orchestrator.stop()
            s = self._orchestrator._stats
            print(f"\n🗼 Detached. {s['texts_translated']} texts · {s['total_tokens']} tokens.")

    async def cmd_status(self, args):
        if self._orchestrator:
            st = self._orchestrator.get_status()
            print(f"State: {st['state']}"); print(f"Cycles: {st['cycles']}")
            print(f"Translated: {st['texts_translated']}"); print(f"Tokens: {st['total_tokens']}")
            print(f"Agents:")
            for name, m in st.get("agents", {}).items():
                print(f"  {name}: {m.get('cycles',0)} cycles, {m.get('texts',0)} texts")
        else:
            print("Idle. 'babel attach <game>' to start.")

    async def cmd_glossary(self, args):
        if args.action == "add":
            if self._glossary:
                self._glossary.learn(args.term, args.translation, args.context, args.game)
                print(f"✓ {args.term} → {args.translation}")
            else:
                g = GlossaryAgent(BabelConfig(), ContextBus()); await g.activate()
                g.learn(args.term, args.translation, args.context, args.game)
                print(f"✓ {args.term} → {args.translation}")
        elif args.action == "search":
            if self._glossary:
                r = self._glossary.lookup(args.term); print(f"{args.term} → {r or '未找到'}")
            else: print("未连接")
        elif args.action == "list":
            if self._glossary:
                s = self._glossary.get_stats(); print(json.dumps(s, indent=2, ensure_ascii=False))

    async def cmd_games(self, args):
        if args.action == "list":
            s = self._game_db.get_stats(); print(f"Games: {s['games']}")
            for name in self._game_db._games: print(f"  - {name}")
        elif args.action == "add":
            self._game_db.add_game(args.name, args.engine, args.hook)
            print(f"✓ {args.name}")
        elif args.action == "info":
            data = self._game_db.get_game(args.name)
            print(json.dumps(data, indent=2, ensure_ascii=False) if data else "Not found")

    async def cmd_detect(self, args):
        lang = LanguageDetector.detect(args.text)
        print(f"Text: {args.text}")
        print(f"Language: {lang.value} ({lang.name})")

    async def cmd_dub(self, args):
        voice = args.voice or "narrator_female"
        print(f"🎙 Dubbing: {args.text}")
        path = await self._tts.synthesize(args.text, voice=voice, speed=args.speed)
        if path: print(f"Audio: {path}")
        else: print("Failed.")

    async def cmd_serve(self, args):
        import uvicorn
        print(f"🌐 Babel API @ http://{args.host}:{args.port}")
        print(f"   Swagger: http://{args.host}:{args.port}/docs")
        uvicorn.run("api.server:app", host=args.host, port=args.port, reload=args.reload)


def main():
    parser = argparse.ArgumentParser(description="Babel (巴别塔) — AI通用游戏实时本地化引擎")
    subs = parser.add_subparsers(dest="command")

    p = subs.add_parser("translate", help="翻译文本")
    p.add_argument("text"); p.add_argument("--source",default="auto"); p.add_argument("--target",default="zh")
    p.add_argument("--location",default="general"); p.add_argument("--state",default="exploration")

    p = subs.add_parser("batch", help="批量翻译文件"); p.add_argument("file")
    p.add_argument("--source",default="auto"); p.add_argument("--target",default="zh")

    p = subs.add_parser("attach", help="附加到游戏"); p.add_argument("game")
    p.add_argument("--no-tts",action="store_true"); p.add_argument("--no-overlay",action="store_true")

    subs.add_parser("status", help="查看状态"); subs.add_parser("detach", help="分离")
    p = subs.add_parser("glossary", help="术语库"); p.add_argument("action",choices=["add","search","list"])
    p.add_argument("--term"); p.add_argument("--translation"); p.add_argument("--context",default="")
    p.add_argument("--game",default="")

    p = subs.add_parser("games", help="游戏数据库"); p.add_argument("action",choices=["list","add","info"])
    p.add_argument("--name"); p.add_argument("--engine",default="unknown"); p.add_argument("--hook",default="")

    p = subs.add_parser("detect", help="语言检测"); p.add_argument("text")
    p = subs.add_parser("dub", help="语音合成"); p.add_argument("text")
    p.add_argument("--voice"); p.add_argument("--speed",type=float,default=1.0)

    p = subs.add_parser("serve", help="启动API"); p.add_argument("--host",default="0.0.0.0")
    p.add_argument("--port",type=int,default=8004); p.add_argument("--reload",action="store_true")

    args = parser.parse_args()
    if not args.command: parser.print_help(); return
    cli = BabelCLI(); asyncio.run(getattr(cli, f"cmd_{args.command}")(args))

if __name__ == "__main__": main()
