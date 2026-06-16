# OCR to Notes — Design Spec

**Date:** 2026-06-16  
**Status:** Approved

---

## 概述

一个 macOS 桌面工具，用户提供一张或多张图片（支持社交媒体截图、文档、名片等），自动通过 Claude Vision API 提取文字、合并去重并进行智能分析归类，将结果保存到 Mac 原生 Notes 应用中。多张截图场景下，用户可确认顺序后再处理，Claude 负责去除截图间的重复内容。

---

## 目录结构

```
cc_personal/
└── ocr_to_notes/
    ├── .gitignore         # 排除 __pycache__、.env、临时图片等
    ├── ocr_to_notes.py    # 主程序
    ├── requirements.txt   # 依赖：anthropic、tkinterdnd2
    ├── README.md          # 使用说明
    └── docs/
        └── superpowers/
            └── specs/
                └── 2026-06-16-ocr-to-notes-design.md
```

---

## 架构

单文件 Python 脚本，四层结构：

```
[GUI 层 - Tkinter]  →  [OCR 层]  →  [分析层]  →  [Notes 层 - AppleScript]
                      Claude Vision  Claude分析
```

运行方式：`python ocr_to_notes.py`

---

## GUI 界面布局

```
┌──────────────────────────────────────────────┐
│  图片选择区                                    │
│  ┌────────────────────────────────────────┐  │
│  │         拖拽图片到此处（支持多选）        │  │
│  └────────────────────────────────────────┘  │
│  [ 选择文件（可多选） ]  [ 从 Photos 导入 ]    │
│                                              │
│  图片排序区（选入多张后显示）                   │
│  ┌──────────────────────────────────────┐   │
│  │ [1] 缩略图A  [2] 缩略图B  [3] 缩略图C │   │
│  │  ← →（拖拽或点击左右箭头调整顺序）     │   │
│  │  [ × 移除 ]                           │   │
│  └──────────────────────────────────────┘   │
│  [ + 继续添加图片 ]                           │
│                                              │
│  [ 确认顺序，提取并分析 ]                      │
│                                              │
│  ┌── 清洗版 ──┬── 原始版 ──┐                 │
│  │  核心内容   │  完整文字   │（两个 Tab）     │
│  │  （可编辑） │  （可编辑） │                 │
│  └───────────┴────────────┘                 │
│                                              │
│  分析结果面板                                 │
│  ┌────────────────────────────────────────┐  │
│  │  类型：社交媒体截图                      │  │
│  │  建议标题：催进度邮件三种温度版本          │  │
│  │  建议文件夹：职场                        │  │
│  │  关键字段：[平级版] [跨部门版] ...       │  │
│  └────────────────────────────────────────┘  │
│                                              │
│  笔记标题：[建议标题，可编辑             ]    │
│  目标文件夹：[建议文件夹，可编辑         ]    │
│                                              │
│  [ 新建笔记 ]  [ 追加到已有笔记 ]             │
│                                              │
│  状态栏：就绪 / 识别中… / 分析中… / 已保存    │
└──────────────────────────────────────────────┘
```

---

## 图片来源（三种）

| 来源 | 实现方式 |
|------|--------|
| 拖拽文件（Finder） | `tkinterdnd2` DnD，支持一次拖入多张，追加到排序列表 |
| 拖拽图片（Photos） | 同上，从 Photos 直接拖入，系统自动导出临时文件，`tkinterdnd2` 接收路径 |
| 文件选择 | `tkinter.filedialog.askopenfilenames`（复数），过滤 jpg/png/webp/gif，追加到排序列表 |
| 从 Photos 导入（按钮） | AppleScript 获取 Photos 当前选中的所有图片，导出到 `/tmp/ocr_temp_<timestamp>_<n>.jpg`，按选中顺序追加 |

---

## 数据流

```
用户选择一张或多张图片
    ↓
排序区展示缩略图列表，用户确认/调整顺序
    ↓
点击"确认顺序，提取并分析"
    ↓
按顺序读取所有图片 → 各自 base64 编码
    ↓
第一步：Claude Vision API 提取文字（单张 / 多张合并调用）
  - 单张：提取全部文字，保留原始格式
  - 多张：一次调用传入所有图片，prompt 要求：
    "以下是同一内容的多张截图，按顺序提取所有文字，
     合并为完整内容，去除截图间重叠的重复部分，
     保持段落结构连贯"
    ↓
第二步：Claude 分析（同一模型）
  输入：合并后的原始文字
  输出 JSON：
  {
    "category": "社交媒体截图",
    "suggested_title": "催进度邮件三种温度版本",
    "suggested_folder": "职场",
    "cleaned_content": "（去除UI噪音后的核心内容）",
    "structured_data": { "关键字段": "..." },
    "summary": "..."
  }
    ↓
GUI 更新：
  - 原始版 Tab：显示合并后的完整文字
  - 清洗版 Tab：显示 cleaned_content
  - 分析面板：显示类型、标题、文件夹建议
  - 标题输入框：预填 suggested_title
  - 文件夹输入框：预填 suggested_folder
    ↓
用户确认 / 修改内容和标题
    ↓
用户选择保存方式
  ├─ 新建笔记：使用标题输入框的值 → AppleScript 创建笔记（自动创建文件夹如不存在）
  └─ 追加到已有笔记：弹出笔记列表 → 用户选择 → AppleScript 追加内容
    ↓
状态栏显示"已保存"
```

---

## Claude 分析说明

两步 API 调用策略：

**第一步（OCR + 合并去重）：** 将所有图片一次传入，prompt 要求按顺序提取、合并内容并去除截图间的重叠部分，保留原始格式。

**第二步（分析）：** 基于合并后的原始文字进行分析，返回结构化 JSON，包含：

- `category`：内容类型（社交媒体截图 / 收据 / 名片 / 文章 / 表格 / 笔记 / 其他）
- `suggested_title`：建议笔记标题
- `suggested_folder`：建议 Notes 文件夹
- `cleaned_content`：去除 UI 噪音（时间栏、点赞数、话题标签等）后的核心内容
- `structured_data`：关键字段提取（如收据的金额日期、名片的联系方式）
- `summary`：一句话摘要

---

## Notes 操作（AppleScript）

**新建笔记（指定文件夹，不存在则创建）：**
```applescript
tell application "Notes"
    if not (exists folder "<文件夹名>") then
        make new folder with properties {name:"<文件夹名>"}
    end if
    make new note at folder "<文件夹名>" with properties {name:"<标题>", body:"<内容>"}
end tell
```

**获取笔记列表（用于追加选择）：**
```applescript
tell application "Notes"
    get name of every note
end tell
```

**追加到已有笔记：**
```applescript
tell application "Notes"
    set theNote to first note whose name is "<笔记名>"
    set body of theNote to (body of theNote) & "\n\n" & "<新内容>"
end tell
```

---

## 环境变量

| 变量名 | 用途 |
|--------|------|
| `ANTHROPIC_BASE_URL` | Claude API proxy 地址 |
| `ANTHROPIC_AUTH_TOKEN` | 认证 token（优先）|
| `ANTHROPIC_API_KEY` | 认证 token（备用）|
| `ANTHROPIC_MODEL` | 使用的模型 |

启动时检测以上变量，任一缺失则弹出提示框并退出。

---

## 错误处理

| 场景 | 处理方式 |
|------|--------|
| 环境变量未设置 | 启动时检测，弹出提示框说明缺失变量，退出 |
| 图片格式不支持 | 文件选择时过滤，拖拽时检测后提示 |
| 图片文件不存在 | 提示文件路径无效 |
| 排序列表为空时点击处理 | 提示"请先添加至少一张图片" |
| Claude OCR 调用失败 | 弹出错误详情，允许重试 |
| Claude 分析调用失败 | 降级处理：显示原始文字，分析面板显示"分析失败，请手动填写标题" |
| Photos 未授权 | 提示用户在系统偏好设置中授权 |
| Photos 无选中图片 | 提示用户先在 Photos 中选择图片 |
| Notes 写入失败 | 弹出错误，文字保留在文本框可手动复制 |
| 追加时找不到指定笔记 | 提示用户重新选择 |

---

## 依赖

```
anthropic>=0.20.0
tkinterdnd2>=0.3.0
```

Tkinter 为 Python 标准库，无需额外安装。`tkinterdnd2` 提供拖拽支持（包括从 Finder 和 Photos 直接拖入），为必须依赖。

---

## 运行前提

1. Python 3.x（macOS 自带）
2. `pip install anthropic tkinterdnd2`
3. 设置环境变量（`source ~/.claude_env`）
4. 首次运行需授权 Terminal 访问 Notes 和 Photos 应用

---

## GitHub 管理

`ocr_to_notes/` 目录作为独立 Git 仓库管理：

- `git init` 初始化，推送到 GitHub 个人仓库
- `.gitignore` 排除：`__pycache__/`、`*.pyc`、`/tmp/ocr_temp_*`、`.env` 等敏感文件
- 环境变量**不提交**，README 中说明需自行配置

---

## 不在范围内

- 云端同步或历史记录
- 图片编辑功能
- 非 macOS 平台支持
