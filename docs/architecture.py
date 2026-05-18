"""
Babel Architecture — 架构文档

完整的 Babel 系统架构说明。
"""

ARCHITECTURE_DOC = """
# Babel (巴别塔) 系统架构

## 概述
Babel 是一个 AI 驱动的通用游戏实时本地化引擎。
通过 Hook + OCR + AI翻译 + 注入，实现对任何 Windows 游戏的实时汉化。

## 系统分层

```
┌──────────────────────────────────────┐
│          API / CLI / Web            │  接口层
├──────────────────────────────────────┤
│  Maestro (DAG 编排 · 6层拓扑)       │  编排层
├──────────┬──────────┬───────────────┤
│ Hooker   │ OCREye   │               │  文本捕获层
├──────────┴──────────┴───────────────┤
│  Parser · Glossary                  │  文本处理层
├──────────────────────────────────────┤
│  Translator (4模型并行+投票)         │  翻译层
├──────────┬───────────────────────────┤
│ Injector │ Dubber                    │  注入层
├──────────┴───────────────────────────┤
│  QualityGuard · Tracer              │  质量层
└──────────────────────────────────────┘
```

## DAG 拓扑

第1层: Hooker ∥ OCREye         (文本捕获 · 并行)
第2层: Parser                   (解析 · 语境标注)
第3层: Glossary                 (术语查询)
第4层: Translator              (AI翻译 · 多模型)
第5层: Injector ∥ Dubber       (注入+配音 · 并行)
第6层: QualityGuard            (质量校验 · 内部)

## 数据流

Game → Hook/OCR → TextSegment → ContextBus
     → Parser → Glossary → Translator
     → Injector/Dubber → Game

## 支持的引擎
- UE4/UE5: FSlateApplication::Render Hook
- RE Engine: via.font.FontManager Hook
- Unity: TextMeshPro Hook
- Godot: TextServer Hook
- 通用: GDI/DirectX Hook + OCR 后备

## 翻译模型策略
- 视觉理解: Gemini 2.5 Flash (低延迟)
- 深度翻译: DeepSeek V4 Pro (高精度)
- 代码相关: Claude Sonnet 4
- TTS: MiMo-TTS V2.5
- 后备: GPT-4o

## 性能指标
- Hook 延迟: < 1ms
- OCR 延迟: < 200ms (EasyOCR)
- 翻译延迟: < 2s (并行投票)
- 端到端: < 3s (首次) · < 200ms (缓存命中)
"""

def get_architecture_doc():
    return ARCHITECTURE_DOC
