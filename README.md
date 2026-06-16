# OCR to Notes

## 中文说明

### 用途

将图片（截图、照片等）中的文字通过 Claude Vision API 提取，并自动分析归类，保存到 macOS 原生 Notes 应用。支持单张或多张截图（自动合并去重），内容以 Markdown 格式渲染后写入 Notes。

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

### 一键启动

双击项目目录中的 `启动 OCR to Notes.command`（首次运行需在系统设置 → 隐私与安全性中点「仍要打开」）。

也可以在终端手动运行：

```bash
source ~/.claude_env
cd /path/to/ocr_to_notes
/opt/homebrew/bin/python3.12 ocr_to_notes.py
```

### 使用方式

1. **添加图片**（两种方式任选）：
   - 从 Finder 或 Photos 直接拖拽到窗口的拖拽区域（支持多选）
   - 点击「选择文件（可多选）」通过文件对话框选择
2. **多张截图排序**：用 ← → 按钮调整顺序，× 删除不需要的
3. **提取并分析**：点击「确认顺序，提取并分析」
4. **查看结果**：
   - 「清洗版」：去除 UI 噪音（时间栏、点赞数、话题标签等）后的核心内容
   - 「原始版」：完整提取的文字
   - 分析结果面板：内容类型、一句话摘要
5. **填写保存信息**：
   - 笔记标题（Claude 自动建议，可修改）
   - 目标文件夹（从下拉选择现有文件夹，或手动输入）
   - 支持子文件夹格式：`主文件夹 / 子文件夹`（不存在时自动创建）
   - 点击 `↻` 按钮刷新文件夹列表
6. **保存**：
   - 「新建笔记」：在指定文件夹新建笔记
   - 「追加到已有笔记」：从列表选择目标笔记并追加
7. **处理下一批**：点击「清空，处理下一批」重置所有内容，无需重启

### Notes 格式说明

内容以 HTML 写入 Notes，Markdown 格式自动转换：

| Markdown | Notes 显示 |
| --- | --- |
| `# 标题` / `## 标题` | 二级标题（粗体大字） |
| `### 标题` | 三级标题 |
| `**粗体**` | 粗体 |
| `*斜体*` | 斜体 |
| `---` | 分隔线 |

### 首次运行注意事项

首次使用时，macOS 会弹出权限请求，需要允许访问「备忘录」。

### 注意事项

- 不要将 `.env` 或含有 token 的文件提交到 Git
- 系统自带的 Python 3.9 与 tkinterdnd2 在部分 macOS 版本上存在兼容性问题，建议使用 Python 3.12

---

## English

### Purpose

Extract text from images (screenshots, photos, etc.) using Claude Vision API, analyze and categorize the content, then save it to macOS Notes. Supports single or multiple screenshots (automatically merged and deduplicated). Content is rendered from Markdown to HTML before writing to Notes.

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

### One-click launch

Double-click `启动 OCR to Notes.command` in the project folder (on first run, go to System Settings → Privacy & Security and click "Open Anyway").

Or run manually in terminal:

```bash
source ~/.claude_env
cd /path/to/ocr_to_notes
/opt/homebrew/bin/python3.12 ocr_to_notes.py
```

### How to use

1. **Add images** (two ways):
   - Drag from Finder or Photos directly into the drop zone (multi-select supported)
   - Click "选择文件（可多选）" to pick files via dialog
2. **Reorder multiple screenshots**: use ← → buttons to adjust order, × to remove
3. **Extract and analyze**: click "确认顺序，提取并分析"
4. **Review results**:
   - "清洗版" tab: core content with UI noise removed (timestamps, likes, hashtags, etc.)
   - "原始版" tab: full extracted text
   - Analysis panel: content type and one-line summary
5. **Fill in save info**:
   - Note title (auto-suggested by Claude, editable)
   - Target folder (pick from dropdown or type manually)
   - Subfolder format supported: `Parent / Child` (auto-created if not exists)
   - Click `↻` to refresh the folder list
6. **Save**:
   - "新建笔记": create a new note in the specified folder
   - "追加到已有笔记": select a target note from the list and append content
7. **Next batch**: click "清空，处理下一批" to reset everything without restarting

### Notes formatting

Content is written to Notes as HTML, with Markdown automatically converted:

| Markdown | Notes display |
| --- | --- |
| `# heading` / `## heading` | H2 heading |
| `### heading` | H3 heading |
| `**bold**` | Bold |
| `*italic*` | Italic |
| `---` | Horizontal rule |

### First run

On first use, macOS will request permission to access Notes.

### Notes

- Never commit `.env` files or files containing API tokens to Git
- System Python 3.9 has known compatibility issues with tkinterdnd2 on some macOS versions — use Python 3.12
