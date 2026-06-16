# OCR to Notes

## 中文说明

### 用途

将图片（截图、照片等）中的文字通过 Claude Vision API 提取，并自动分析归类，保存到 macOS 原生 Notes 应用。支持单张或多张截图（自动合并去重）。

### 前置条件

- macOS 12+
- Python 3.12（推荐使用 Homebrew 安装：`brew install python@3.12`）
- 已配置环境变量（见下方）

### 安装依赖

```bash
pip3.12 install anthropic tkinterdnd2 pillow
```

### 环境变量配置

在 `~/.claude_env` 或 shell 配置文件中设置：

```bash
export ANTHROPIC_BASE_URL=http://your-proxy/anthropic/
export ANTHROPIC_AUTH_TOKEN=your_token_here
export ANTHROPIC_MODEL=claude-sonnet-latest
```

运行前执行：

```bash
source ~/.claude_env
```

### 运行

```bash
/opt/homebrew/bin/python3.12 ocr_to_notes.py
```

### 使用方式

1. **添加图片**（三种方式任选）：
   - 从 Finder 或 Photos 直接拖拽到窗口的拖拽区域
   - 点击「选择文件（可多选）」通过文件对话框选择
   - 在 Photos 中选中图片后，点击「从 Photos 导入」
2. **多张截图排序**：用 ← → 按钮调整顺序，× 删除不需要的
3. **提取并分析**：点击「确认顺序，提取并分析」
4. **查看结果**：
   - 「清洗版」：去除 UI 噪音后的核心内容
   - 「原始版」：完整提取的文字
   - 分析结果面板：内容类型、摘要
5. **修改**：标题和文件夹可在保存前编辑
6. **保存**：
   - 「新建笔记」：在指定文件夹新建笔记（文件夹不存在时自动创建）
   - 「追加到已有笔记」：从列表选择目标笔记并追加

### 首次运行注意事项

首次使用时，macOS 会弹出权限请求：

- 允许访问「照片」（从 Photos 导入功能需要）
- 允许访问「备忘录」（保存笔记功能需要）

### 注意事项

- 不要将 `.env` 或含有 token 的文件提交到 Git
- 系统自带的 Python 3.9 与 tkinterdnd2 在部分 macOS 版本上存在兼容性问题，建议使用 Python 3.12

---

## English

### Purpose

Extract text from images (screenshots, photos, etc.) using Claude Vision API, analyze and categorize the content, then save it to macOS Notes. Supports single or multiple screenshots (automatically merged and deduplicated).

### Prerequisites

- macOS 12+
- Python 3.12 (recommended via Homebrew: `brew install python@3.12`)
- Environment variables configured (see below)

### Install dependencies

```bash
pip3.12 install anthropic tkinterdnd2 pillow
```

### Environment variables

Set in `~/.claude_env` or your shell config:

```bash
export ANTHROPIC_BASE_URL=http://your-proxy/anthropic/
export ANTHROPIC_AUTH_TOKEN=your_token_here
export ANTHROPIC_MODEL=claude-sonnet-latest
```

Before running:

```bash
source ~/.claude_env
```

### Run

```bash
/opt/homebrew/bin/python3.12 ocr_to_notes.py
```

### How to use

1. **Add images** (three ways):
   - Drag from Finder or Photos directly into the drop zone
   - Click "选择文件（可多选）" to pick files via dialog
   - Select photos in Photos app, then click "从 Photos 导入"
2. **Reorder multiple screenshots**: use ← → buttons to adjust order, × to remove
3. **Extract and analyze**: click "确认顺序，提取并分析"
4. **Review results**:
   - "清洗版" tab: core content with UI noise removed
   - "原始版" tab: full extracted text
   - Analysis panel: content type and summary
5. **Edit**: title and folder can be edited before saving
6. **Save**:
   - "新建笔记": create a new note in the specified folder (folder auto-created if needed)
   - "追加到已有笔记": select a target note from the list and append content

### First run

On first use, macOS will request permission to access:

- Photos (required for "从 Photos 导入")
- Notes (required for saving notes)

### Notes

- Never commit `.env` files or files containing API tokens to Git
- System Python 3.9 has known compatibility issues with tkinterdnd2 on some macOS versions — use Python 3.12
