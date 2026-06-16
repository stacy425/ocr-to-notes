# OCR to Notes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a macOS desktop GUI tool that extracts text from one or more screenshots via Claude Vision API, performs intelligent analysis/categorization, and saves the result to Mac Notes via AppleScript.

**Architecture:** Single-file Python application (`ocr_to_notes.py`) using `tkinterdnd2` for the GUI with drag-and-drop support. Two Claude API calls handle OCR+merge and structured analysis. AppleScript bridges to Mac Notes for reading and writing.

**Tech Stack:** Python 3.x, Tkinter + tkinterdnd2, Anthropic Python SDK, AppleScript (via `osascript`), GitHub for version control.

---

## File Map

| File | Responsibility |
|------|---------------|
| `ocr_to_notes/ocr_to_notes.py` | Main application — all GUI, Claude API calls, AppleScript helpers |
| `ocr_to_notes/requirements.txt` | Python dependencies |
| `ocr_to_notes/.gitignore` | Exclude cache, tmp files, secrets |
| `ocr_to_notes/README.md` | Setup and usage instructions (CN + EN) |

---

## Task 1: Project scaffold and environment check

**Files:**
- Create: `ocr_to_notes/requirements.txt`
- Create: `ocr_to_notes/.gitignore`
- Create: `ocr_to_notes/ocr_to_notes.py` (skeleton only)

- [ ] **Step 1: Create requirements.txt**

```
anthropic>=0.20.0
tkinterdnd2>=0.3.0
```

- [ ] **Step 2: Create .gitignore**

```
__pycache__/
*.pyc
*.pyo
.env
.env.*
/tmp/ocr_temp_*
.DS_Store
```

- [ ] **Step 3: Create ocr_to_notes.py skeleton with env check**

```python
import os
import sys
import tkinter as tk
from tkinter import messagebox


REQUIRED_ENV_VARS = ["ANTHROPIC_BASE_URL", "ANTHROPIC_MODEL"]
AUTH_ENV_VARS = ["ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY"]


def check_env():
    missing = [v for v in REQUIRED_ENV_VARS if not os.environ.get(v)]
    has_auth = any(os.environ.get(v) for v in AUTH_ENV_VARS)
    if not has_auth:
        missing.append("ANTHROPIC_AUTH_TOKEN or ANTHROPIC_API_KEY")
    if missing:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "环境变量缺失",
            "以下环境变量未设置，请先执行 source ~/.claude_env：\n\n" + "\n".join(missing)
        )
        root.destroy()
        sys.exit(1)


if __name__ == "__main__":
    check_env()
    print("env ok")
```

- [ ] **Step 4: Install dependencies**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
pip install anthropic tkinterdnd2
```

Expected: both packages install without error.

- [ ] **Step 5: Verify env check works**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
python ocr_to_notes.py
```

Expected: prints `env ok` if env vars are set, or shows error dialog and exits if missing.

- [ ] **Step 6: Init git repo**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
git init
git add requirements.txt .gitignore ocr_to_notes.py
git commit -m "feat: project scaffold with env check"
```

---

## Task 2: Claude API helpers (OCR + analysis)

**Files:**
- Modify: `ocr_to_notes/ocr_to_notes.py`

- [ ] **Step 1: Add Anthropic client factory and OCR function**

Add after the `check_env` function:

```python
import base64
import json
from anthropic import Anthropic


def get_client():
    api_key = os.environ.get("ANTHROPIC_AUTH_TOKEN") or os.environ.get("ANTHROPIC_API_KEY")
    return Anthropic(
        base_url=os.environ["ANTHROPIC_BASE_URL"],
        api_key=api_key,
    )


def encode_image(path: str) -> tuple[str, str]:
    """Return (base64_data, media_type) for a local image file."""
    ext = os.path.splitext(path)[1].lower()
    media_type_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }
    media_type = media_type_map.get(ext, "image/jpeg")
    with open(path, "rb") as f:
        data = base64.standard_b64encode(f.read()).decode("utf-8")
    return data, media_type


def ocr_images(image_paths: list[str]) -> str:
    """Extract and merge text from one or more images via Claude Vision."""
    client = get_client()
    model = os.environ["ANTHROPIC_MODEL"]

    image_blocks = []
    for path in image_paths:
        data, media_type = encode_image(path)
        image_blocks.append({
            "type": "image",
            "source": {"type": "base64", "media_type": media_type, "data": data},
        })

    if len(image_paths) == 1:
        prompt = "请提取图片中的所有文字内容，保持原始格式和段落结构。"
    else:
        prompt = (
            "以下是同一内容的多张截图，请按顺序提取所有文字，"
            "合并为完整内容，去除截图间重叠的重复部分，保持段落结构连贯。"
        )

    content = image_blocks + [{"type": "text", "text": prompt}]
    response = client.messages.create(
        model=model,
        max_tokens=4096,
        messages=[{"role": "user", "content": content}],
    )
    return response.content[0].text
```

- [ ] **Step 2: Add analysis function**

```python
ANALYSIS_PROMPT = """请分析以下文字内容，返回 JSON 格式结果（不要加 markdown 代码块）：
{
  "category": "内容类型（社交媒体截图/收据/名片/文章/表格/笔记/其他）",
  "suggested_title": "建议的笔记标题",
  "suggested_folder": "建议保存到哪个 Notes 文件夹",
  "cleaned_content": "去除UI噪音（时间栏、点赞数、话题标签等）后的核心内容",
  "structured_data": {},
  "summary": "一句话摘要"
}

文字内容：
"""


def analyze_text(raw_text: str) -> dict:
    """Analyze extracted text and return structured metadata."""
    client = get_client()
    model = os.environ["ANTHROPIC_MODEL"]
    response = client.messages.create(
        model=model,
        max_tokens=2048,
        messages=[{"role": "user", "content": ANALYSIS_PROMPT + raw_text}],
    )
    text = response.content[0].text.strip()
    # Strip markdown code fences if model wraps anyway
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return json.loads(text)
```

- [ ] **Step 3: Smoke-test API helpers from the REPL**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
python - <<'EOF'
from ocr_to_notes import ocr_images, analyze_text
# Use any local image for a quick test
import sys, os
if len(sys.argv) > 1:
    path = sys.argv[1]
else:
    # create a tiny test PNG
    import struct, zlib
    def make_png():
        def chunk(name, data):
            c = name + data
            return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xffffffff)
        ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
        idat = zlib.compress(b'\x00\xff\xff\xff')
        return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) + chunk(b'IDAT', idat) + chunk(b'IEND', b'')
    path = "/tmp/test_ocr.png"
    open(path, "wb").write(make_png())
text = ocr_images([path])
print("OCR result:", repr(text[:200]))
EOF
```

Expected: prints OCR result without error.

- [ ] **Step 4: Commit**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
git add ocr_to_notes.py
git commit -m "feat: add Claude OCR and analysis helpers"
```

---

## Task 3: AppleScript helpers for Notes

**Files:**
- Modify: `ocr_to_notes/ocr_to_notes.py`

- [ ] **Step 1: Add run_applescript helper and Notes functions**

```python
import subprocess


def run_applescript(script: str) -> str:
    result = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"AppleScript error: {result.stderr.strip()}")
    return result.stdout.strip()


def get_note_names() -> list[str]:
    """Return list of all note names from Mac Notes."""
    script = 'tell application "Notes" to get name of every note'
    raw = run_applescript(script)
    if not raw:
        return []
    return [n.strip() for n in raw.split(",")]


def create_note(title: str, body: str, folder: str = "") -> None:
    """Create a new note. Creates folder if it doesn't exist."""
    safe_title = title.replace('"', '\\"')
    safe_body = body.replace("\\", "\\\\").replace('"', '\\"')
    if folder:
        safe_folder = folder.replace('"', '\\"')
        script = f'''
tell application "Notes"
    if not (exists folder "{safe_folder}") then
        make new folder with properties {{name:"{safe_folder}"}}
    end if
    make new note at folder "{safe_folder}" with properties {{name:"{safe_title}", body:"{safe_body}"}}
end tell'''
    else:
        script = f'''
tell application "Notes"
    make new note with properties {{name:"{safe_title}", body:"{safe_body}"}}
end tell'''
    run_applescript(script)


def append_to_note(note_name: str, content: str) -> None:
    """Append content to an existing note."""
    safe_name = note_name.replace('"', '\\"')
    safe_content = content.replace("\\", "\\\\").replace('"', '\\"')
    script = f'''
tell application "Notes"
    set theNote to first note whose name is "{safe_name}"
    set body of theNote to (body of theNote) & "\\n\\n" & "{safe_content}"
end tell'''
    run_applescript(script)
```

- [ ] **Step 2: Smoke-test Notes helpers**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
python - <<'EOF'
from ocr_to_notes import get_note_names, create_note
names = get_note_names()
print(f"Found {len(names)} notes")
create_note("OCR Test Note", "This is a test from ocr_to_notes.py", "OCR测试")
print("Note created OK")
EOF
```

Expected: prints note count, then "Note created OK". Check Mac Notes app to verify the note appears in "OCR测试" folder.

- [ ] **Step 3: Commit**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
git add ocr_to_notes.py
git commit -m "feat: add AppleScript helpers for Mac Notes"
```

---

## Task 4: Main window and image sorting area

**Files:**
- Modify: `ocr_to_notes/ocr_to_notes.py`

- [ ] **Step 1: Add App class skeleton with tkinterdnd2 root and image list state**

Replace the `if __name__ == "__main__":` block with:

```python
from tkinterdnd2 import TkinterDnD, DND_FILES
from tkinter import ttk, filedialog
from PIL import Image, ImageTk   # pillow for thumbnails


SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
THUMB_SIZE = (80, 80)


class App:
    def __init__(self):
        self.root = TkinterDnD.Tk()
        self.root.title("OCR to Notes")
        self.root.resizable(False, False)

        # State
        self.image_paths: list[str] = []   # ordered list of paths
        self.thumb_refs: list[ImageTk.PhotoImage] = []  # prevent GC
        self.raw_text: str = ""
        self.analysis: dict = {}

        self._build_ui()
        self.root.mainloop()


    def _build_ui(self):
        pad = {"padx": 8, "pady": 4}

        # ── Drop zone ──────────────────────────────────────────
        self.drop_frame = tk.LabelFrame(self.root, text="拖拽图片到此处（支持多选）",
                                        width=480, height=80)
        self.drop_frame.pack(fill="x", **pad)
        self.drop_frame.pack_propagate(False)
        self.drop_frame.drop_target_register(DND_FILES)
        self.drop_frame.dnd_bind("<<Drop>>", self._on_drop)

        # ── Buttons row ────────────────────────────────────────
        btn_frame = tk.Frame(self.root)
        btn_frame.pack(fill="x", **pad)
        tk.Button(btn_frame, text="选择文件（可多选）", command=self._choose_files).pack(side="left")
        tk.Button(btn_frame, text="从 Photos 导入", command=self._import_from_photos).pack(side="left", padx=4)

        # ── Thumbnail sorting area ─────────────────────────────
        self.thumb_frame = tk.LabelFrame(self.root, text="图片排序")
        self.thumb_frame.pack(fill="x", **pad)

        # ── Process button ─────────────────────────────────────
        tk.Button(self.root, text="确认顺序，提取并分析",
                  command=self._process, bg="#4a90d9", fg="white",
                  font=("", 12, "bold")).pack(fill="x", **pad)

        # ── Result tabs ────────────────────────────────────────
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, **pad)

        self.cleaned_text = tk.Text(self.notebook, height=10, wrap="word")
        self.raw_text_widget = tk.Text(self.notebook, height=10, wrap="word")
        self.notebook.add(self.cleaned_text, text="清洗版")
        self.notebook.add(self.raw_text_widget, text="原始版")

        # ── Analysis panel ─────────────────────────────────────
        analysis_frame = tk.LabelFrame(self.root, text="分析结果")
        analysis_frame.pack(fill="x", **pad)
        self.lbl_category = tk.Label(analysis_frame, text="类型：—", anchor="w")
        self.lbl_category.pack(fill="x")
        self.lbl_summary = tk.Label(analysis_frame, text="摘要：—", anchor="w", wraplength=460)
        self.lbl_summary.pack(fill="x")

        # ── Save controls ──────────────────────────────────────
        save_frame = tk.Frame(self.root)
        save_frame.pack(fill="x", **pad)
        tk.Label(save_frame, text="笔记标题：").grid(row=0, column=0, sticky="w")
        self.title_var = tk.StringVar()
        tk.Entry(save_frame, textvariable=self.title_var, width=40).grid(row=0, column=1, sticky="ew")
        tk.Label(save_frame, text="目标文件夹：").grid(row=1, column=0, sticky="w")
        self.folder_var = tk.StringVar()
        tk.Entry(save_frame, textvariable=self.folder_var, width=40).grid(row=1, column=1, sticky="ew")
        save_frame.columnconfigure(1, weight=1)

        action_frame = tk.Frame(self.root)
        action_frame.pack(fill="x", **pad)
        tk.Button(action_frame, text="新建笔记", command=self._save_new_note).pack(side="left")
        tk.Button(action_frame, text="追加到已有笔记", command=self._append_note).pack(side="left", padx=4)

        # ── Status bar ─────────────────────────────────────────
        self.status_var = tk.StringVar(value="就绪")
        tk.Label(self.root, textvariable=self.status_var, anchor="w",
                 relief="sunken").pack(fill="x", side="bottom")


    # ── Placeholder handlers (implemented in later tasks) ──────
    def _on_drop(self, event): pass
    def _choose_files(self): pass
    def _import_from_photos(self): pass
    def _process(self): pass
    def _save_new_note(self): pass
    def _append_note(self): pass
    def _refresh_thumbs(self): pass


if __name__ == "__main__":
    check_env()
    App()
```

- [ ] **Step 2: Install Pillow (needed for thumbnails)**

```bash
pip install pillow
```

Add to `requirements.txt`:

```
anthropic>=0.20.0
tkinterdnd2>=0.3.0
pillow>=10.0.0
```

- [ ] **Step 3: Launch and verify window appears**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
python ocr_to_notes.py
```

Expected: window opens with drop zone, buttons, empty notebook tabs, save controls, and status bar. All buttons are clickable (do nothing yet).

- [ ] **Step 4: Commit**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
git add ocr_to_notes.py requirements.txt
git commit -m "feat: main window skeleton with all UI sections"
```

---

## Task 5: Image input — file picker, drag-and-drop, Photos import

**Files:**
- Modify: `ocr_to_notes/ocr_to_notes.py`

- [ ] **Step 1: Implement _add_images helper and _refresh_thumbs**

Replace the placeholder `_refresh_thumbs` and add `_add_images`:

```python
def _add_images(self, paths: list[str]):
    valid_exts = SUPPORTED_EXTS
    added = 0
    for p in paths:
        p = p.strip().strip("{}")  # tkinterdnd2 wraps paths with braces on macOS
        if not os.path.isfile(p):
            continue
        if os.path.splitext(p)[1].lower() not in valid_exts:
            messagebox.showwarning("格式不支持", f"跳过不支持的文件：{os.path.basename(p)}\n支持格式：jpg/png/gif/webp")
            continue
        if p not in self.image_paths:
            self.image_paths.append(p)
            added += 1
    if added:
        self._refresh_thumbs()
        self.status_var.set(f"已添加 {len(self.image_paths)} 张图片")


def _refresh_thumbs(self):
    # Destroy previous widgets
    for w in self.thumb_frame.winfo_children():
        w.destroy()
    self.thumb_refs.clear()

    for idx, path in enumerate(self.image_paths):
        frame = tk.Frame(self.thumb_frame, relief="ridge", bd=1)
        frame.grid(row=0, column=idx, padx=4, pady=4)

        try:
            img = Image.open(path)
            img.thumbnail(THUMB_SIZE)
            photo = ImageTk.PhotoImage(img)
        except Exception:
            photo = None
        self.thumb_refs.append(photo)

        if photo:
            tk.Label(frame, image=photo).pack()
        tk.Label(frame, text=f"{idx+1}", font=("", 9)).pack()

        btn_frame = tk.Frame(frame)
        btn_frame.pack()
        if idx > 0:
            tk.Button(btn_frame, text="←", width=2,
                      command=lambda i=idx: self._move_image(i, -1)).pack(side="left")
        if idx < len(self.image_paths) - 1:
            tk.Button(btn_frame, text="→", width=2,
                      command=lambda i=idx: self._move_image(i, 1)).pack(side="left")
        tk.Button(btn_frame, text="×", width=2, fg="red",
                  command=lambda i=idx: self._remove_image(i)).pack(side="left")


def _move_image(self, idx: int, direction: int):
    new_idx = idx + direction
    self.image_paths[idx], self.image_paths[new_idx] = \
        self.image_paths[new_idx], self.image_paths[idx]
    self._refresh_thumbs()


def _remove_image(self, idx: int):
    self.image_paths.pop(idx)
    self._refresh_thumbs()
    self.status_var.set(f"已添加 {len(self.image_paths)} 张图片")
```

- [ ] **Step 2: Implement _on_drop and _choose_files**

```python
def _on_drop(self, event):
    # tkinterdnd2 gives space-separated paths, braces around paths with spaces
    raw = event.data
    # Split on spaces but respect brace groups
    import re
    paths = re.findall(r'\{[^}]+\}|\S+', raw)
    self._add_images(paths)


def _choose_files(self):
    paths = filedialog.askopenfilenames(
        title="选择图片",
        filetypes=[("图片文件", "*.jpg *.jpeg *.png *.gif *.webp"), ("所有文件", "*.*")]
    )
    self._add_images(list(paths))
```

- [ ] **Step 3: Implement _import_from_photos**

```python
def _import_from_photos(self):
    import time
    script = '''
tell application "Photos"
    set sel to (get selection)
    if sel is {} then
        return "ERROR:no_selection"
    end if
    set outPaths to {}
    repeat with i from 1 to count of sel
        set ts to (do shell script "date +%s%N")
        set outPath to "/tmp/ocr_temp_" & ts & "_" & i & ".jpg"
        export {item i of sel} to (POSIX file outPath) with using originals
        set end of outPaths to outPath
    end repeat
    return outPaths
end tell'''
    try:
        result = run_applescript(script)
    except RuntimeError as e:
        if "not authorized" in str(e).lower():
            messagebox.showerror("权限不足", "请在「系统设置 → 隐私与安全性 → 照片」中授权 Terminal 访问 Photos。")
        else:
            messagebox.showerror("Photos 导入失败", str(e))
        return
    if result.startswith("ERROR:no_selection"):
        messagebox.showinfo("无选中图片", "请先在 Photos 中选择图片，然后再点此按钮。")
        return
    paths = [p.strip() for p in result.split(",") if p.strip()]
    self._add_images(paths)
```

- [ ] **Step 4: Test all three input methods**

```bash
python ocr_to_notes.py
```

Verify:
1. Drag a JPEG from Finder into the drop zone → thumbnail appears with index number
2. Click "选择文件" → pick multiple files → thumbnails appear
3. Open Photos, select a photo, click "从 Photos 导入" → thumbnail appears
4. Use ← → buttons to reorder → order updates
5. Click × to remove an image → thumbnail disappears

- [ ] **Step 5: Commit**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
git add ocr_to_notes.py
git commit -m "feat: image input via drag-and-drop, file picker, and Photos import"
```

---

## Task 6: Process button — OCR + analysis + UI update

**Files:**
- Modify: `ocr_to_notes/ocr_to_notes.py`

- [ ] **Step 1: Implement _process with threading to keep UI responsive**

```python
import threading


def _process(self):
    if not self.image_paths:
        messagebox.showwarning("无图片", "请先添加至少一张图片。")
        return

    self.status_var.set("识别中…")
    self.root.update_idletasks()

    def worker():
        try:
            raw = ocr_images(self.image_paths)
        except Exception as e:
            self.root.after(0, lambda: self._on_process_error(f"OCR 失败：{e}"))
            return

        self.raw_text = raw
        self.root.after(0, lambda: self._update_raw_tab(raw))
        self.root.after(0, lambda: self.status_var.set("分析中…"))

        try:
            result = analyze_text(raw)
            self.analysis = result
            self.root.after(0, lambda: self._update_analysis_ui(result))
        except Exception as e:
            self.root.after(0, lambda: self._on_analysis_error(str(e), raw))

    threading.Thread(target=worker, daemon=True).start()


def _update_raw_tab(self, text: str):
    self.raw_text_widget.delete("1.0", "end")
    self.raw_text_widget.insert("1.0", text)


def _update_analysis_ui(self, result: dict):
    # Cleaned tab
    cleaned = result.get("cleaned_content", self.raw_text)
    self.cleaned_text.delete("1.0", "end")
    self.cleaned_text.insert("1.0", cleaned)

    # Analysis panel
    self.lbl_category.config(text=f"类型：{result.get('category', '—')}")
    self.lbl_summary.config(text=f"摘要：{result.get('summary', '—')}")

    # Pre-fill save fields
    self.title_var.set(result.get("suggested_title", ""))
    self.folder_var.set(result.get("suggested_folder", ""))

    self.status_var.set("分析完成，请确认后保存")


def _on_process_error(self, msg: str):
    self.status_var.set("识别失败")
    messagebox.showerror("识别失败", msg)


def _on_analysis_error(self, msg: str, raw: str):
    self.cleaned_text.delete("1.0", "end")
    self.cleaned_text.insert("1.0", raw)
    self.lbl_category.config(text="类型：—")
    self.lbl_summary.config(text="摘要：分析失败，请手动填写标题")
    self.status_var.set("分析失败，已显示原始文字")
    messagebox.showwarning("分析失败", f"Claude 分析未成功，已回退到原始文字。\n\n{msg}")
```

- [ ] **Step 2: Test with a real screenshot**

```bash
python ocr_to_notes.py
```

1. Add the test screenshot from Photos or a local file
2. Click "确认顺序，提取并分析"
3. Verify status bar shows "识别中…" then "分析中…" then "分析完成"
4. Verify raw tab shows full OCR text
5. Verify cleaned tab shows cleaned content
6. Verify analysis panel shows category and summary
7. Verify title and folder fields are pre-filled

- [ ] **Step 3: Commit**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
git add ocr_to_notes.py
git commit -m "feat: process button with OCR, analysis, and UI update"
```

---

## Task 7: Save to Notes — new note and append

**Files:**
- Modify: `ocr_to_notes/ocr_to_notes.py`

- [ ] **Step 1: Implement _save_new_note**

```python
def _save_new_note(self):
    content = self.cleaned_text.get("1.0", "end").strip()
    if not content:
        messagebox.showwarning("无内容", "请先提取文字后再保存。")
        return
    title = self.title_var.get().strip()
    if not title:
        messagebox.showwarning("缺少标题", "请填写笔记标题。")
        return
    folder = self.folder_var.get().strip()
    try:
        create_note(title, content, folder)
        self.status_var.set(f"已保存：{title}")
        messagebox.showinfo("保存成功", f"笔记「{title}」已保存到 Notes。")
    except Exception as e:
        messagebox.showerror("保存失败", f"写入 Notes 失败：\n{e}\n\n内容已保留在文本框，可手动复制。")
```

- [ ] **Step 2: Implement _append_note**

```python
def _append_note(self):
    content = self.cleaned_text.get("1.0", "end").strip()
    if not content:
        messagebox.showwarning("无内容", "请先提取文字后再保存。")
        return
    try:
        names = get_note_names()
    except Exception as e:
        messagebox.showerror("获取笔记列表失败", str(e))
        return
    if not names:
        messagebox.showinfo("无笔记", "Notes 中暂无笔记，请使用「新建笔记」。")
        return

    # Dialog to pick a note
    dialog = tk.Toplevel(self.root)
    dialog.title("选择要追加的笔记")
    dialog.grab_set()
    tk.Label(dialog, text="选择目标笔记：").pack(padx=12, pady=(12, 4))
    listbox = tk.Listbox(dialog, width=50, height=15)
    listbox.pack(padx=12, pady=4)
    for name in names:
        listbox.insert("end", name)

    chosen = tk.StringVar()

    def on_confirm():
        sel = listbox.curselection()
        if not sel:
            messagebox.showwarning("未选择", "请选择一个笔记。", parent=dialog)
            return
        chosen.set(names[sel[0]])
        dialog.destroy()

    tk.Button(dialog, text="确认追加", command=on_confirm).pack(pady=(4, 12))
    dialog.wait_window()

    note_name = chosen.get()
    if not note_name:
        return
    try:
        append_to_note(note_name, content)
        self.status_var.set(f"已追加到：{note_name}")
        messagebox.showinfo("追加成功", f"内容已追加到笔记「{note_name}」。")
    except Exception as e:
        messagebox.showerror("追加失败", f"追加到 Notes 失败：\n{e}\n\n内容已保留在文本框，可手动复制。")
```

- [ ] **Step 3: Test new note and append flows**

```bash
python ocr_to_notes.py
```

1. Extract text from an image
2. Click "新建笔记" → verify note appears in Mac Notes with correct title and folder
3. Extract text again
4. Click "追加到已有笔记" → pick the note created above → verify content is appended

- [ ] **Step 4: Commit**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
git add ocr_to_notes.py
git commit -m "feat: save to Notes — new note and append flows"
```

---

## Task 8: README and GitHub push

**Files:**
- Create: `ocr_to_notes/README.md`

- [ ] **Step 1: Write README.md (CN + EN)**

```markdown
# OCR to Notes

## 中文说明

### 用途

将图片（截图、照片等）中的文字通过 Claude Vision API 提取，并自动分析归类，保存到 macOS 原生 Notes 应用。

### 前置条件

- macOS 12+
- Python 3.x（系统自带）
- 已配置环境变量（见下方）

### 安装依赖

pip install anthropic tkinterdnd2 pillow

### 环境变量配置

在 `~/.claude_env` 或 shell 配置文件中设置：

export ANTHROPIC_BASE_URL=http://localhost:6655/anthropic/
export ANTHROPIC_AUTH_TOKEN=your_token_here
export ANTHROPIC_MODEL=claude-sonnet-latest

运行前执行：

source ~/.claude_env

### 运行

python ocr_to_notes.py

### 使用方式

1. 拖拽图片到窗口，或点击「选择文件」/「从 Photos 导入」
2. 若有多张截图，用 ← → 调整顺序，× 删除不需要的
3. 点击「确认顺序，提取并分析」
4. 查看清洗版/原始版文字，确认分析结果
5. 修改标题和文件夹（可选）
6. 点击「新建笔记」或「追加到已有笔记」

### 注意事项

- 首次运行需授权 Terminal 访问「照片」和「备忘录」应用
- 不要将 `.env` 或含有 token 的文件提交到 Git

---

## English

### Purpose

Extract text from images (screenshots, photos, etc.) using Claude Vision API, analyze and categorize the content, then save it to macOS Notes.

### Prerequisites

- macOS 12+
- Python 3.x (system default)
- Environment variables configured (see below)

### Install dependencies

pip install anthropic tkinterdnd2 pillow

### Environment variables

Set in `~/.claude_env` or your shell config:

export ANTHROPIC_BASE_URL=http://localhost:6655/anthropic/
export ANTHROPIC_AUTH_TOKEN=your_token_here
export ANTHROPIC_MODEL=claude-sonnet-latest

Before running:

source ~/.claude_env

### Run

python ocr_to_notes.py

### How to use

1. Drag images into the window, or click "选择文件" / "从 Photos 导入"
2. For multiple screenshots, use ← → to reorder and × to remove
3. Click "确认顺序，提取并分析" to extract and analyze
4. Review the cleaned / raw text and analysis results
5. Edit the note title and folder if needed
6. Click "新建笔记" (new note) or "追加到已有笔记" (append to existing note)

### Notes

- On first run, grant Terminal access to Photos and Notes in System Settings → Privacy & Security
- Never commit `.env` files or files containing API tokens to Git
```

- [ ] **Step 2: Create GitHub repo and push**

```bash
cd /Users/I317802/Documents/cc_personal/ocr_to_notes
git add README.md
git commit -m "docs: add bilingual README"

# Create repo on GitHub (replace YOUR_USERNAME)
gh repo create YOUR_USERNAME/ocr-to-notes --public --source=. --remote=origin --push
```

Expected: repository created and code pushed to GitHub.

- [ ] **Step 3: Verify repo on GitHub**

Open the GitHub URL printed by the previous command in a browser and confirm all files are present: `ocr_to_notes.py`, `requirements.txt`, `.gitignore`, `README.md`, `docs/`.

---

## Edge Cases

- **多张图片顺序错误**：排序区 ← → 箭头允许任意调整，处理前需用户明确点击"确认顺序"按钮。
- **Claude 返回非 JSON**：`analyze_text` 会剥除 markdown 代码块，若仍无法解析则触发 `_on_analysis_error` 降级流程。
- **Notes 文件夹名含特殊字符**：AppleScript 中已对 `"` 转义，其他特殊字符由 macOS AppleScript 引擎处理。
- **Photos 导出路径冲突**：导出路径含纳秒时间戳 + 序号，碰撞概率极低。
- **图片尺寸过大**：Claude API 支持最大约 5MB base64 图片，超大图片会被 API 拒绝，错误通过 `_on_process_error` 展示。
- **追加时笔记被删除**：AppleScript `first note whose name is` 查找失败，`run_applescript` 抛出 `RuntimeError`，显示错误弹窗，内容保留在文本框。
