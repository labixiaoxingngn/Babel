"""
Babel API Server — FastAPI (Extended)

完整 REST API：
- 实时翻译
- 游戏附加/分离
- 术语库管理
- 翻译历史
- 语音合成
- 质量报告
- 游戏数据库
- WebSocket 实时推送
"""

import asyncio, logging, json, time
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict

from core.config import BabelConfig, LangPair, GameGenre
from core.context_bus import ContextBus
from core.orchestrator import BabelOrchestrator
from core.agent_base import AgentRole
from agents.hooker import HookerAgent
from agents.ocrey import OCREyeAgent
from agents.parser import ParserAgent
from agents.glossary import GlossaryAgent
from agents.translator import TranslatorAgent
from agents.injector import InjectorAgent
from agents.dubber import DubberAgent
from agents.qualityguard import QualityGuardAgent
from agents.tracer import TracerAgent
from tools.game_db import GameDatabase
from tools.language_detector import LanguageDetector, Language
from tools.quality_checker import QualityChecker

logger = logging.getLogger(__name__)

_bus: ContextBus = ContextBus()
_config: BabelConfig = BabelConfig()
_orchestrator: Optional[BabelOrchestrator] = None
_loop_task = None
_game_db = GameDatabase()
_ws_clients: List[WebSocket] = []

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Babel API starting..."); yield
    if _orchestrator: await _orchestrator.stop()

app = FastAPI(title="Babel (巴别塔) API", description="AI通用游戏实时本地化引擎",
              version="0.5.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                    allow_headers=["*"])

# ── 模型 ─────────────────────────────────────
class TranslateRequest(BaseModel):
    text: str; source_lang: str = "auto"; target_lang: str = "zh"
    context: Optional[str] = None; location: str = "general"
    game_state: str = "exploration"

class AttachRequest(BaseModel):
    game_window: str; source_lang: str = "auto"; target_lang: str = "zh"
    tts_enabled: bool = True; overlay_enabled: bool = True

class GlossaryRequest(BaseModel):
    source: str; translated: str; context: str = ""; game: str = ""

class BatchTranslateRequest(BaseModel):
    texts: List[str]; source_lang: str = "auto"; target_lang: str = "zh"

class GameInfoRequest(BaseModel):
    name: str; engine: str = ""; hook_module: str = ""

# ── 端点 ─────────────────────────────────────
@app.get("/health")
async def health(): return {"status":"ok","service":"babel","version":"0.5.0"}

@app.get("/")
async def root(): return {"name":"Babel","description":"AI通用游戏实时本地化引擎","docs":"/docs"}

@app.post("/api/v1/translate")
async def translate(req: TranslateRequest):
    global _orchestrator
    if not _orchestrator:
        await _init_translate_only()
    snap = await _orchestrator.translate_text(req.text, req.context or "")
    return {"source": req.text, "translated": snap.translated_text if snap else "",
            "model": snap.model_used if snap else "", "cached": snap.cached if snap else False}

@app.post("/api/v1/translate/batch")
async def translate_batch(req: BatchTranslateRequest):
    global _orchestrator
    if not _orchestrator: await _init_translate_only()
    results = []
    for text in req.texts:
        snap = await _orchestrator.translate_text(text)
        results.append({"source": text, "translated": snap.translated_text if snap else "",
                         "cached": snap.cached if snap else False})
    return {"results": results, "count": len(results)}

@app.post("/api/v1/attach")
async def attach(req: AttachRequest):
    global _orchestrator, _bus, _config, _loop_task
    if _orchestrator and _orchestrator._running:
        raise HTTPException(409, "Already attached")
    _config = BabelConfig(lang_pair=LangPair.AUTO_ZH, tts_enabled=req.tts_enabled,
                           hook_target=req.game_window)
    _bus = ContextBus()
    _orchestrator = BabelOrchestrator(_config, _bus)
    for cls in [HookerAgent, OCREyeAgent, ParserAgent, GlossaryAgent,
                 TranslatorAgent, InjectorAgent, DubberAgent,
                 QualityGuardAgent, TracerAgent]:
        a = cls(_config, _bus); _orchestrator.register(a); await a.activate()
    _loop_task = asyncio.create_task(_orchestrator.start())
    await _broadcast_ws({"type":"attached","game":req.game_window})
    return {"status":"attached","game":req.game_window,"agents":len(_orchestrator.agents)}

@app.post("/api/v1/detach")
async def detach():
    global _orchestrator, _loop_task
    if not _orchestrator: raise HTTPException(404, "Not attached")
    await _orchestrator.stop()
    if _loop_task: _loop_task.cancel(); _loop_task = None
    stats = _orchestrator._stats; _orchestrator = None
    await _broadcast_ws({"type":"detached","stats":stats})
    return {"status":"detached","stats":stats}

@app.get("/api/v1/status")
async def status():
    if not _orchestrator: return {"status":"idle","agents":0}
    return _orchestrator.get_status()

@app.post("/api/v1/glossary")
async def glossary_add(req: GlossaryRequest):
    global _orchestrator
    if _orchestrator:
        ga = _orchestrator.agents.get(AgentRole.GLOSSARY)
        if ga: ga.learn(req.source, req.translated, req.context, req.game)
    return {"source":req.source,"translated":req.translated,"context":req.context}

@app.get("/api/v1/glossary")
async def glossary_search(q: str = Query(...), context: str = ""):
    if _orchestrator:
        ga = _orchestrator.agents.get(AgentRole.GLOSSARY)
        if ga:
            result = ga.lookup(q)
            return {"term":q,"translation":result,"context":context}
    return {"term":q,"translation":None}

@app.get("/api/v1/glossary/all")
async def glossary_all():
    if _orchestrator:
        ga = _orchestrator.agents.get(AgentRole.GLOSSARY)
        if ga: return {"stats":ga.get_stats(),"context":""}
    return {"terms":{}}

@app.post("/api/v1/detect-language")
async def detect_language(req: TranslateRequest):
    lang = LanguageDetector.detect(req.text)
    return {"text":req.text,"language":lang.value,"language_name":lang.name}

@app.post("/api/v1/check-quality")
async def check_quality(req: TranslateRequest):
    checker = QualityChecker()
    report = checker.check(req.text, req.context or "", location=req.location)
    return {"source":req.text,"translated":req.context,"report":{
        "score":report.score,"completeness":report.completeness,
        "fluency":report.fluency,"terminology":report.terminology,
        "issues":report.issues,"suggestions":report.suggestions}}

@app.get("/api/v1/games")
async def list_games(): return {"games":_game_db.get_stats()}

@app.post("/api/v1/games")
async def add_game(req: GameInfoRequest):
    _game_db.add_game(req.name, req.engine, req.hook_module)
    return {"added":req.name}

@app.get("/api/v1/games/{name}")
async def get_game(name: str):
    data = _game_db.get_game(name)
    return {"name":name,"data":data} if data else {"name":name,"data":None}

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept(); _ws_clients.append(ws)
    try:
        while True:
            data = await ws.receive_text()
            if data == "status":
                s = await status()
                await ws.send_json(s)
    except WebSocketDisconnect:
        _ws_clients.remove(ws)

async def _broadcast_ws(data: dict):
    for ws in _ws_clients:
        try: await ws.send_json(data)
        except Exception: _ws_clients.remove(ws)

async def _init_translate_only():
    global _orchestrator, _bus
    _bus = ContextBus(); _config = BabelConfig()
    _orchestrator = BabelOrchestrator(_config, _bus)
    _orchestrator.register(TranslatorAgent(_config, _bus))
    _orchestrator.register(GlossaryAgent(_config, _bus))
    for a in _orchestrator.agents.values(): await a.activate()
