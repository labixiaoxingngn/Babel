"""
Babel Quickstart Guide

快速开始使用 Babel 进行游戏实时翻译。
"""

QUICKSTART = """
# Babel 快速开始指南

## 1. 安装

```bash
cd /data/babel
pip install -r requirements.txt
```

## 2. 翻译测试

```bash
python3 babel_cli.py translate "Hello World"
```

## 3. 附加到游戏

```bash
python3 babel_cli.py attach "It Takes Two"
```

## 4. 启动 API 服务

```bash
python3 babel_cli.py serve --port 8004
```

## 5. Web Dashboard

```bash
python3 babel_cli.py web --port 8080
# 打开 http://localhost:8080
```

## 6. 术语管理

```bash
python3 babel_cli.py glossary add "HP" "生命值"
python3 babel_cli.py glossary search "HP"
```

## 7. 语言检测

```bash
python3 babel_cli.py detect "こんにちは"
```

## 支持的游戏 (部分)

- It Takes Two (UE4)
- Devil May Cry 5 (RE Engine)
- Sifu (UE4)
- Elden Ring (FromSoft)
- Valheim (Unity)
- Pratfall (Godot 4 .NET)
- Green Hell (Unity)
- 以及任何 Windows 游戏 (Hook + OCR 通用模式)

## API 端点

- POST /api/v1/translate - 翻译文本
- POST /api/v1/attach - 附加到游戏
- POST /api/v1/detach - 分离
- GET /api/v1/status - 状态
- POST /api/v1/glossary - 添加术语
- GET /api/v1/glossary?q=term - 查询术语
- POST /api/v1/detect-language - 语言检测
- POST /api/v1/check-quality - 质量检查
- GET /api/v1/games - 游戏列表
- WebSocket /ws - 实时推送
"""

def get_quickstart():
    return QUICKSTART
