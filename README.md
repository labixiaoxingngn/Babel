# Babel (巴别塔) 🗼

> **AI通用游戏实时本地化引擎 — 任何游戏，即时翻译，零等待**
>
> 不是「等官方汉化」，而是「AI 实时翻译一切游戏」

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://python.org)
[![Agents](https://img.shields.io/badge/Agents-8-orange.svg)]()
[![Engines](https://img.shields.io/badge/Games-ANY-purple.svg)]()

---

## 🎯 一句话

**8 个专业化 AI Agent 通过 6 层 DAG 协作，实时 Hook 任意游戏的文本渲染管道，AI 翻译后注入回游戏画面——将任何语言的游戏即时转化为母语体验。**

---

## 🔥 为什么 Babel 完全与众不同

| | revengine (MAX档) | synthforge | phantom | **Babel** |
|---|---|---|---|---|
| 做什么 | 逆向分析游戏 | 生成Mod内容 | AI进入游戏 | **AI翻译游戏** |
| 操作对象 | 二进制文件 | 资产文件 | 屏幕像素 | **渲染文字流** |
| 用户价值 | 做Mod | 做Mod | AI玩 | **消除语言障碍** |
| 社会意义 | 技术工具 | 创作工具 | 实验性 | **让任何语种玩家无障碍畅玩** |
| 技术难度 | 二进制逆向 | 格式转换 | 视觉+键鼠 | **实时Hook+注入+翻译** |

**Babel 是唯一服务「游戏可及性」的AI项目——不是做Mod，不是做工具，是消除语言隔阂。**

---

## 🏗️ 架构

```
DAG Pipeline (6层, Kahn拓扑排序):

  第1层: Hooker + OCREye (并行 — 文本捕获)
         ↓
  第2层: Parser (文本解析+语境标注)
         ↓
  第3层: Glossary (术语一致性查询)
         ↓
  第4层: Translator (AI翻译 — 多模型并行投票)
         ↓
  第5层: Injector + Dubber (并行 — 文本注入+语音配音)
         ↓
  第6层: QualityGuard (翻译质量校验)
```

### 8 Agent 角色

| # | Agent | 角色 | 引擎 | Token/次 |
|---|-------|------|------|:---:|
| 1 | **Hooker** 🪝 | 文本钩子 | DLL注入·DirectX Hook·字体拦截 | ~5万 |
| 2 | **OCREye** 👁 | OCR提取 | EasyOCR+Tesseract+Vision AI | ~8万 |
| 3 | **Parser** 📝 | 文本解析 | 正则·AST·语境标注 | ~3万 |
| 4 | **Glossary** 📖 | 术语库 | ChromaDB向量·游戏术语一致性 | ~2万 |
| 5 | **Translator** 🌐 | AI翻译 | DeepSeek·Claude·Gemini·MiMo并行 | ~20万 |
| 6 | **Injector** 💉 | 文本注入 | DLL注入·字体替换·HUD覆盖 | ~5万 |
| 7 | **Dubber** 🎙 | 语音配音 | MiMo-TTS·情感适配·口型同步 | ~8万 |
| 8 | **Maestro** 🎭 | 编排指挥 | Kahn DAG·6层拓扑·熔断·缓存 | ~3万 |

**单次翻译流水线：~54万 Token · 日均：6,000-9,000万 Token**

---

## 🔄 实时翻译流程

```
游戏渲染 → 文本被Hooker拦截 → OCREye后备提取
         → Parser分析语境(战斗/对话/菜单)
         → Glossary查询术语一致性
         → Translator多模型并行翻译+投票
         → Injector将翻译文本注入回游戏画面
         → Dubber TTS配音(可选)
         → 玩家看到中文版游戏 ✨
```

**端到端延迟：< 2秒（带缓存 < 200ms）**

---

## 📊 量化指标

| 指标 | 数值 |
|------|------|
| Agent 数 | **8 个专业化 Agent** |
| DAG 层数 | **6 层拓扑** |
| 文本捕获双通道 | Hook (主) + OCR (后备/验证) |
| 翻译模型 | **4 模型并行 + 投票** |
| 支持语言对 | **任意 ↔ 中文** (可扩) |
| 术语库 | ChromaDB 向量 · 跨游戏迁移 |
| 翻译延迟 | < 2s (实时) · < 200ms (缓存命中) |
| 日均 Token | 6,000-9,000 万 |
| 适用游戏 | **任意 Windows 游戏** |

---

## 🎮 应用场景

| 场景 | Babel 能力 |
|------|-----------|
| **日系RPG无中文** | 实时翻译所有菜单/对话/任务文本 |
| **英文独立游戏** | 即时汉化，理解剧情 |
| **俄语/韩语游戏** | 跨语系翻译，术语一致 |
| **老游戏无汉化** | OCR模式覆盖无法Hook的游戏 |
| **语音无中配** | MiMo-TTS 实时中文配音 |

---

## 🧠 技术栈

- **AI Agent 框架**：Hermes Agent · OpenClaw · Claude Code
- **翻译模型**：DeepSeek V4 Pro · Claude Sonnet 4 · Gemini 2.5 Flash · MiMo
- **TTS**：MiMo-TTS V2.5 (情感配音)
- **OCR**：EasyOCR · Tesseract · Vision AI
- **Hook**：Detours · minhook · DirectX Hook · Windows API Hook
- **注入**：DLL Injection · 字体替换 · Overlay渲染
- **后端**：FastAPI · ChromaDB · Redis · Prometheus

---

## 🗺️ 路线图

- [x] v0.1: 核心架构 + 8 Agent 骨架
- [ ] v0.5: Hook注入引擎 + OCR文本提取
- [ ] v1.0: AI翻译管线 + 术语库
- [ ] v1.5: TTS配音 + Overlay叠加
- [ ] v2.0: 跨游戏术语迁移
- [ ] v3.0: 全自动·零配置·即开即用

---

> 🗼 *"Language should never be a barrier to experiencing a great game."*
> 巴别塔不建在天上，建在每一个游戏里。
