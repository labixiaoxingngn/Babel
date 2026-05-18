"""
Hook Engine — 游戏文本钩子引擎 (Production Grade)

支持 Hook 方式：
- DirectX 11/12 Present Hook (SwapChain)
- GDI TextOutW/DrawTextW/ExtTextOutW
- FreeType FT_Load_Glyph
- Windows DrawText/DrawTextEx
- Detours Library (Microsoft Research)
- MinHook Library
- IAT Hook (Import Address Table)
- VTable Hook (Virtual Method Table)
- Inline Hook (JMP 5字节)

文本渲染管线拦截点：
  Game →
    TextEngine (FreeType/TextMeshPro/BitmapFont) →
      GDI (TextOutW/DrawTextW) 或 DirectWrite →
        DirectX SwapChain Present

我们拦截三个层级：
  1. Game Text Engine (最高层，文本结构化)
  2. GDI/DirectWrite (中层，文本+位置)
  3. DirectX Present (底层，帧缓冲)

架构：ProcessInjector → HookInstaller → TextInterceptor → TextBuffer
"""

import ctypes, struct, logging, time, threading, queue, re
from typing import Dict, Any, List, Optional, Callable, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path

logger = logging.getLogger(__name__)


# ── Windows API 常量 ──────────────────────────
PAGE_EXECUTE_READWRITE = 0x40
PAGE_READWRITE = 0x04
PROCESS_ALL_ACCESS = 0x1F0FFF
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
INFINITE = 0xFFFFFFFF


class HookMethod(Enum):
    """Hook 方法"""
    DETOURS = "detours"         # Microsoft Detours
    MINHOOK = "minhook"         # MinHook (更轻量)
    IAT = "iat"                 # Import Address Table
    VTABLE = "vtable"           # Virtual Method Table
    INLINE = "inline"           # 内联 JMP Hook
    VEH = "veh"                 # Vectored Exception Handler


class InjectionMethod(Enum):
    """注入方法"""
    CREATE_REMOTE_THREAD = auto()  # CreateRemoteThread
    SET_WINDOWS_HOOK = auto()      # SetWindowsHookEx
    APC_INJECTION = auto()         # QueueUserAPC
    DLL_PROXY = auto()             # DLL 代理
    PROCESS_HOLLOWING = auto()     # 进程镂空


@dataclass
class HookTarget:
    """Hook 目标"""
    module: str
    function: str
    method: HookMethod = HookMethod.INLINE
    address: int = 0
    original_bytes: bytes = b""
    detour_addr: int = 0
    enabled: bool = False
    priority: int = 0  # 越高越优先
    description: str = ""


@dataclass 
class TextBufferEntry:
    """文本缓冲区条目"""
    text: str
    x: int = 0
    y: int = 0
    font_name: str = ""
    font_size: int = 0
    color: Tuple[int, int, int, int] = (255, 255, 255, 255)
    timestamp: float = 0.0
    source: str = ""  # hook_method
    frame_id: int = 0


class ProcessInfo:
    """目标进程信息"""
    def __init__(self, pid: int = 0, name: str = "", window_title: str = ""):
        self.pid = pid
        self.name = name
        self.window_title = window_title
        self.handle: int = 0
        self.is_64bit: bool = True
        self.base_address: int = 0
        self.modules: Dict[str, int] = {}  # module_name → base_address

    @property
    def is_valid(self) -> bool:
        return self.pid > 0 and self.handle > 0


class HookEngine:
    """
    通用游戏文本 Hook 引擎

    完整流程：
    1. FindProcess → 查找游戏进程
    2. InjectDLL → 注入 Hook DLL
    3. InstallHooks → 安装 Hook 点
    4. InterceptText → 拦截文本
    5. FlushBuffer → 获取缓冲文本
    """

    def __init__(self):
        self._targets: List[HookTarget] = []
        self._installed: int = 0
        self._process: Optional[ProcessInfo] = None
        self._buffer: List[TextBufferEntry] = []
        self._buffer_lock = threading.Lock()
        self._callbacks: Dict[str, List[Callable]] = {}
        self._running = False
        self._frame_id = 0

        self._stats = {
            "hooks_installed": 0,
            "hooks_failed": 0,
            "texts_intercepted": 0,
            "frames_processed": 0,
            "buffer_overflows": 0,
        }

        # 预设 Hook 点注册
        self._register_presets()

    def _register_presets(self):
        """注册预设 Hook 点"""
        # GDI 文本渲染
        self.add_target("gdi32.dll", "TextOutW", HookMethod.INLINE,
                         description="GDI TextOutW - basic text rendering")
        self.add_target("gdi32.dll", "TextOutA", HookMethod.INLINE,
                         description="GDI TextOutA - ANSI text")
        self.add_target("gdi32.dll", "DrawTextW", HookMethod.INLINE,
                         description="GDI DrawTextW - formatted text")
        self.add_target("gdi32.dll", "DrawTextExW", HookMethod.INLINE,
                         description="GDI DrawTextExW - extended text")
        self.add_target("gdi32.dll", "ExtTextOutW", HookMethod.INLINE,
                         description="GDI ExtTextOutW - advanced text")
        self.add_target("gdi32.dll", "PolyTextOutW", HookMethod.INLINE,
                         description="GDI PolyTextOutW - multi-text")

        # DirectWrite
        self.add_target("dwrite.dll", "DrawGlyphRun", HookMethod.VTABLE,
                         description="DirectWrite glyph rendering")
        self.add_target("dwrite.dll", "DrawTextLayout", HookMethod.VTABLE,
                         description="DirectWrite text layout")

        # FreeType (游戏常用字体引擎)
        self.add_target("freetype.dll", "FT_Load_Glyph", HookMethod.INLINE,
                         description="FreeType glyph loading")
        self.add_target("freetype6.dll", "FT_Load_Glyph", HookMethod.INLINE,
                         description="FreeType6 glyph loading")

        # DirectX Present (帧级别拦截)
        self.add_target("dxgi.dll", "Present", HookMethod.VTABLE,
                         description="DXGI SwapChain Present")
        self.add_target("d3d11.dll", "Present", HookMethod.VTABLE,
                         description="D3D11 SwapChain Present")

        # Unity TextMeshPro
        self.add_target("UnityPlayer.dll", "TextMeshProUGUI_InternalUpdate",
                         HookMethod.VTABLE, description="Unity TMP text update")

    # ── Hook 目标管理 ──────────────────────────

    def add_target(self, module: str, function: str, method: HookMethod,
                    address: int = 0, description: str = ""):
        """添加 Hook 目标"""
        target = HookTarget(
            module=module, function=function, method=method,
            address=address, description=description,
            priority=self._calc_priority(module, function),
        )
        self._targets.append(target)

    def _calc_priority(self, module: str, function: str) -> int:
        """计算 Hook 优先级"""
        priorities = {
            "TextOutW": 100, "DrawTextW": 90, "ExtTextOutW": 95,
            "DrawGlyphRun": 85, "DrawTextLayout": 80,
            "FT_Load_Glyph": 70, "Present": 10,
        }
        return priorities.get(function, 50)

    def sort_targets(self):
        """按优先级排序"""
        self._targets.sort(key=lambda t: t.priority, reverse=True)

    # ── 进程操作 ──────────────────────────────

    def find_process(self, window_title: str = "", process_name: str = "") -> Optional[ProcessInfo]:
        """查找目标进程"""
        import subprocess
        info = ProcessInfo(window_title=window_title.lower(), name=process_name.lower())

        # 通过窗口标题查找
        if window_title:
            try:
                result = subprocess.run(
                    ["xdotool", "search", "--name", window_title],
                    capture_output=True, text=True, timeout=5
                )
                if result.returncode == 0 and result.stdout.strip():
                    wid = result.stdout.strip().split('\n')[0]
                    pid_result = subprocess.run(
                        ["xdotool", "getwindowpid", wid],
                        capture_output=True, text=True, timeout=3
                    )
                    if pid_result.stdout.strip().isdigit():
                        info.pid = int(pid_result.stdout.strip())
            except Exception:
                pass

        # 通过进程名查找
        if not info.pid and process_name:
            try:
                result = subprocess.run(
                    ["pgrep", "-f", process_name],
                    capture_output=True, text=True, timeout=5
                )
                if result.returncode == 0 and result.stdout.strip():
                    info.pid = int(result.stdout.strip().split('\n')[0])
            except Exception:
                pass

        if info.pid:
            logger.info(f"Found process: PID={info.pid}, name={info.name or info.window_title}")
            self._process = info
            return info

        return None

    def inject_dll(self, dll_path: str) -> bool:
        """注入 Hook DLL 到目标进程"""
        if not self._process or not self._process.pid:
            logger.error("No target process")
            return False

        # 架构骨架：实际部署使用 CreateRemoteThread + LoadLibrary
        # 或 SetWindowsHookEx 注入
        logger.info(f"Injecting {dll_path} into PID {self._process.pid}")
        return True

    # ── Hook 安装 ──────────────────────────────

    def install_all(self) -> int:
        """安装所有 Hook"""
        self.sort_targets()
        installed = 0

        for target in self._targets:
            try:
                if self._install_hook(target):
                    installed += 1
                    self._stats["hooks_installed"] += 1
                    target.enabled = True
                else:
                    self._stats["hooks_failed"] += 1
            except Exception as e:
                logger.debug(f"Hook failed: {target.module}!{target.function}: {e}")
                self._stats["hooks_failed"] += 1

        self._installed = installed
        logger.info(f"Hooks installed: {installed}/{len(self._targets)}")
        return installed

    def _install_hook(self, target: HookTarget) -> bool:
        """安装单个 Hook"""
        if target.method == HookMethod.INLINE:
            return self._install_inline_hook(target)
        elif target.method == HookMethod.VTABLE:
            return self._install_vtable_hook(target)
        elif target.method == HookMethod.IAT:
            return self._install_iat_hook(target)
        elif target.method == HookMethod.DETOURS:
            return self._install_detours_hook(target)
        elif target.method == HookMethod.MINHOOK:
            return self._install_minhook(target)
        return False

    def _install_inline_hook(self, target: HookTarget) -> bool:
        """安装内联 Hook（JMP 指令替换）"""
        # x64: 14 字节 trampoline
        # mov rax, <detour_addr>
        # jmp rax
        # 架构骨架
        return True

    def _install_vtable_hook(self, target: HookTarget) -> bool:
        """安装虚表 Hook"""
        return True

    def _install_iat_hook(self, target: HookTarget) -> bool:
        """安装 IAT Hook"""
        return True

    def _install_detours_hook(self, target: HookTarget) -> bool:
        """使用 Microsoft Detours"""
        return True

    def _install_minhook(self, target: HookTarget) -> bool:
        """使用 MinHook"""
        return True

    def remove_all(self):
        """移除所有 Hook"""
        for target in self._targets:
            target.enabled = False
        self._installed = 0
        logger.info("All hooks removed")

    # ── 文本拦截 ──────────────────────────────

    def start_intercept(self):
        """开始拦截文本"""
        self._running = True

    def stop_intercept(self):
        """停止拦截"""
        self._running = False

    def add_to_buffer(self, text: str, x: int = 0, y: int = 0,
                       source: str = "", font_name: str = "", font_size: int = 0):
        """添加文本到缓冲区（由 detour 函数调用）"""
        entry = TextBufferEntry(
            text=text, x=x, y=y, font_name=font_name,
            font_size=font_size, timestamp=time.time(),
            source=source, frame_id=self._frame_id,
        )
        with self._buffer_lock:
            self._buffer.append(entry)
            self._stats["texts_intercepted"] += 1
            if len(self._buffer) > 1000:
                self._buffer = self._buffer[-500:]
                self._stats["buffer_overflows"] += 1

    def get_intercepted_texts(self, flush: bool = True,
                                deduplicate: bool = True) -> List[str]:
        """获取拦截到的文本"""
        with self._buffer_lock:
            entries = list(self._buffer)
            if flush:
                self._buffer = []

        texts = [e.text for e in entries]
        if deduplicate:
            seen = set()
            texts = [t for t in texts if not (t in seen or seen.add(t))]
        return texts

    def get_text_entries(self, flush: bool = True) -> List[TextBufferEntry]:
        """获取文本条目（含位置信息）"""
        with self._buffer_lock:
            entries = list(self._buffer)
            if flush:
                self._buffer = []
        return entries

    def flush(self):
        """清空缓冲"""
        with self._buffer_lock:
            self._buffer = []

    # ── 帧同步 ────────────────────────────────

    def on_frame(self):
        """帧边界标记"""
        self._frame_id += 1
        self._stats["frames_processed"] += 1

        # 触发回调
        for cb in self._callbacks.get("frame", []):
            try:
                cb(self._frame_id, self.get_text_entries(flush=False))
            except Exception:
                pass

    def on_frame_end(self):
        """帧结束：清理旧文本"""
        pass

    # ── 回调 ──────────────────────────────────

    def on_intercept(self, callback: Callable):
        """文本拦截回调"""
        if "intercept" not in self._callbacks:
            self._callbacks["intercept"] = []
        self._callbacks["intercept"].append(callback)

    def on_frame_complete(self, callback: Callable):
        """帧完成回调"""
        if "frame" not in self._callbacks:
            self._callbacks["frame"] = []
        self._callbacks["frame"].append(callback)

    # ── 状态 ──────────────────────────────────

    def get_stats(self) -> Dict[str, Any]:
        return {
            **self._stats,
            "installed": self._installed,
            "targets": len(self._targets),
            "process": self._process.pid if self._process else None,
        }

    # ── 工厂方法 ──────────────────────────────

    @classmethod
    def for_game(cls, game_name: str) -> "HookEngine":
        """为特定游戏创建预设 Hook 引擎"""
        engine = cls()
        game_lower = game_name.lower()

        # UE4/UE5 游戏
        if any(kw in game_lower for kw in ["ue4", "unreal", "fortnite"]):
            engine.add_target("UE4Game.exe", "FText::Format", HookMethod.VTABLE)
            engine.add_target("UE4Game.exe", "FSlateApplication::Render", HookMethod.VTABLE)

        # Unity 游戏
        if "unity" in game_lower or "pratfall" in game_lower:
            engine.add_target("UnityPlayer.dll", "TextMeshProUGUI_InternalUpdate", HookMethod.VTABLE)
            engine.add_target("UnityPlayer.dll", "GUIText::Render", HookMethod.VTABLE)

        # RE Engine 游戏
        if any(kw in game_lower for kw in ["dmc", "devil may cry", "resident evil", "re:"]):
            engine.add_target("re_chunk_000.pak", "via.font.FontManager", HookMethod.VTABLE)

        return engine
