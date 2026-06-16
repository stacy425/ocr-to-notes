# OCR to Notes

> 完整文档将在后续版本中补充。

---

## 中文

### 用途

截图 OCR 识别并整理为笔记的工具脚本。

### 前置条件

- Python 3.10+
- 已安装依赖：`pip install anthropic pillow`
- 已配置环境变量（建议放在 `~/.claude_env`）

### 必需环境变量

| 变量名 | 说明 |
|---|---|
| `ANTHROPIC_BASE_URL` | API proxy 地址 |
| `ANTHROPIC_MODEL` | 使用的模型名称 |
| `ANTHROPIC_AUTH_TOKEN` 或 `ANTHROPIC_API_KEY` | 认证 token |

### 运行方式

```bash
source ~/.claude_env
python ocr_to_notes.py
```

---

## English

### Purpose

A script that performs OCR on screenshots and organizes the result into notes.

### Prerequisites

- Python 3.10+
- Install dependencies: `pip install anthropic pillow`
- Environment variables configured (recommended: `~/.claude_env`)

### Required Environment Variables

| Variable | Description |
|---|---|
| `ANTHROPIC_BASE_URL` | API proxy URL |
| `ANTHROPIC_MODEL` | Model name to use |
| `ANTHROPIC_AUTH_TOKEN` or `ANTHROPIC_API_KEY` | Auth token |

### How to Run

```bash
source ~/.claude_env
python ocr_to_notes.py
```
