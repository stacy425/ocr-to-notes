import base64
import json
import os
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk, filedialog

from anthropic import Anthropic
from tkinterdnd2 import TkinterDnD, DND_FILES
from PIL import Image, ImageTk


SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
THUMB_SIZE = (80, 80)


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
    if not image_paths:
        raise ValueError("image_paths must not be empty")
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


ANALYSIS_TOOL = {
    "name": "save_analysis",
    "description": "Save the analysis result of the text content",
    "input_schema": {
        "type": "object",
        "properties": {
            "category": {
                "type": "string",
                "description": "内容类型：社交媒体截图/收据/名片/文章/表格/笔记/其他"
            },
            "suggested_title": {
                "type": "string",
                "description": "建议的笔记标题"
            },
            "suggested_folder": {
                "type": "string",
                "description": "建议保存到哪个 Notes 文件夹"
            },
            "cleaned_content": {
                "type": "string",
                "description": "去除UI噪音（时间栏、点赞数、话题标签等）后的核心内容"
            },
            "summary": {
                "type": "string",
                "description": "一句话摘要"
            }
        },
        "required": ["category", "suggested_title", "suggested_folder", "cleaned_content", "summary"]
    }
}


def analyze_text(raw_text: str) -> dict:
    """Analyze extracted text and return structured metadata via tool use."""
    client = get_client()
    model = os.environ["ANTHROPIC_MODEL"]
    response = client.messages.create(
        model=model,
        max_tokens=2048,
        tools=[ANALYSIS_TOOL],
        tool_choice={"type": "auto"},
        messages=[{
            "role": "user",
            "content": f"请分析以下文字内容，调用 save_analysis 工具返回结果：\n\n{raw_text}"
        }],
    )
    for block in response.content:
        if block.type == "tool_use" and block.name == "save_analysis":
            return block.input
    raise ValueError("Claude did not call the save_analysis tool")


def run_applescript(script: str) -> str:
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", suffix=".applescript", delete=False, encoding="utf-8") as f:
        f.write(script)
        tmp_path = f.name
    try:
        result = subprocess.run(
            ["osascript", tmp_path],
            capture_output=True, text=True
        )
    finally:
        os.unlink(tmp_path)
    if result.returncode != 0:
        raise RuntimeError(f"AppleScript error: {result.stderr.strip()}")
    return result.stdout.strip()


def get_note_names() -> list[str]:
    """Return list of all note names from Mac Notes."""
    script = '''tell application "Notes"
    set noteNames to name of every note
    set output to ""
    repeat with n in noteNames
        set output to output & n & "\n"
    end repeat
    return output
end tell'''
    raw = run_applescript(script)
    if not raw:
        return []
    return [n for n in raw.splitlines() if n]


def get_folder_names() -> list[str]:
    """Return folder list (with Parent / Child for subfolders) from Mac Notes."""
    script = '''tell application "Notes"
    set topIds to id of every folder of default account
    set output to ""
    repeat with tid in topIds
        set fldr to folder id tid
        set pname to name of fldr
        set subFolders to every folder of fldr
        if (count of subFolders) = 0 then
            set output to output & pname & "\n"
        else
            repeat with sub in subFolders
                try
                    set output to output & pname & " / " & (name of sub) & "\n"
                end try
            end repeat
        end if
    end repeat
    return output
end tell'''
    raw = run_applescript(script)
    if not raw:
        return []
    excluded = {"Recently Deleted"}
    return [n for n in raw.splitlines() if n and n not in excluded]


def _markdown_to_html(text: str, title: str = "") -> str:
    """Convert markdown to HTML supported by Mac Notes."""
    import html as html_mod
    import re

    def esc(s: str) -> str:
        return html_mod.escape(s)

    def inline(s: str) -> str:
        s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
        s = re.sub(r'(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)', r'<i>\1</i>', s)
        return s

    # Collapse 3+ consecutive blank lines into 2
    text = re.sub(r'\n{3,}', '\n\n', text)

    lines = text.split("\n")
    out = []
    if title:
        out.append(f"<h1>{esc(title)}</h1>")
    prev_blank = False
    for line in lines:
        if line.startswith("### "):
            out.append(f"<h3>{inline(esc(line[4:]))}</h3>")
            prev_blank = False
        elif line.startswith("## "):
            out.append(f"<h2>{inline(esc(line[3:]))}</h2>")
            prev_blank = False
        elif line.startswith("# "):
            out.append(f"<h2>{inline(esc(line[2:]))}</h2>")
            prev_blank = False
        elif line.startswith("> "):
            out.append(f"<blockquote>{inline(esc(line[2:]))}</blockquote>")
            prev_blank = False
        elif line.strip() in ("---", "***", "___"):
            out.append("<hr>")
            prev_blank = False
        elif line.startswith("|"):
            if re.match(r'^\|[-| :]+\|$', line.strip()):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            out.append(inline(" &nbsp;|&nbsp; ".join(esc(c) for c in cells)) + "<br>")
            prev_blank = False
        elif line.strip() == "":
            if not prev_blank:
                out.append("<br>")
            prev_blank = True
        else:
            out.append(inline(esc(line)) + "<br>")
            prev_blank = False
    return "".join(out)


def create_note(title: str, body: str, folder: str = "") -> None:
    """Create a new note. folder supports 'Parent / Child' format."""
    with open("/tmp/ocr_note_body.txt", "w", encoding="utf-8") as f:
        f.write(_markdown_to_html(body, title=title))

    if folder and " / " in folder:
        parent, child = [p.strip() for p in folder.split(" / ", 1)]
        safe_parent = parent.replace("\\", "\\\\").replace('"', '\\"')
        safe_child = child.replace("\\", "\\\\").replace('"', '\\"')
        script = f'''set noteBody to do shell script "cat /tmp/ocr_note_body.txt"
tell application "Notes"
    if not (exists folder "{safe_parent}") then
        make new folder with properties {{name:"{safe_parent}"}}
    end if
    set parentFolder to folder "{safe_parent}"
    if not (exists folder "{safe_child}" of parentFolder) then
        make new folder at parentFolder with properties {{name:"{safe_child}"}}
    end if
    make new note at folder "{safe_child}" of parentFolder with properties {{body:noteBody}}
end tell'''
    elif folder:
        safe_folder = folder.replace("\\", "\\\\").replace('"', '\\"')
        script = f'''set noteBody to do shell script "cat /tmp/ocr_note_body.txt"
tell application "Notes"
    if not (exists folder "{safe_folder}") then
        make new folder with properties {{name:"{safe_folder}"}}
    end if
    make new note at folder "{safe_folder}" with properties {{body:noteBody}}
end tell'''
    else:
        script = '''set noteBody to do shell script "cat /tmp/ocr_note_body.txt"
tell application "Notes"
    make new note with properties {body:noteBody}
end tell'''

    run_applescript(script)
    os.unlink("/tmp/ocr_note_body.txt")


def append_to_note(note_name: str, content: str) -> None:
    """Append content to an existing note."""
    safe_name = note_name.replace("\\", "\\\\").replace('"', '\\"')
    with open("/tmp/ocr_note_append.txt", "w", encoding="utf-8") as f:
        f.write("<br><br>" + _markdown_to_html(content))
    script = f'''set appendBody to do shell script "cat /tmp/ocr_note_append.txt"
tell application "Notes"
    set theNote to first note whose name is "{safe_name}"
    set body of theNote to (body of theNote) & appendBody
end tell'''
    run_applescript(script)
    os.unlink("/tmp/ocr_note_append.txt")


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

        # ── Status bar (must be packed first to stay at bottom) ──
        self.status_var = tk.StringVar(value="就绪")
        tk.Label(self.root, textvariable=self.status_var, anchor="w",
                 relief="sunken").pack(fill="x", side="bottom")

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

        # ── Thumbnail sorting area ─────────────────────────────
        self.thumb_frame = tk.LabelFrame(self.root, text="图片排序")
        self.thumb_frame.pack(fill="x", **pad)

        # ── Process button ─────────────────────────────────────
        self.process_btn = tk.Button(self.root, text="确认顺序，提取并分析",
                  command=self._process, bg="#4a90d9", fg="white",
                  font=("", 12, "bold"))
        self.process_btn.pack(fill="x", **pad)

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
        tk.Entry(save_frame, textvariable=self.title_var, width=40).grid(row=0, column=1, columnspan=2, sticky="ew")
        tk.Label(save_frame, text="目标文件夹：").grid(row=1, column=0, sticky="w")
        self.folder_var = tk.StringVar()
        self.folder_combo = ttk.Combobox(save_frame, textvariable=self.folder_var, width=37)
        self.folder_combo.grid(row=1, column=1, sticky="ew")
        tk.Button(save_frame, text="↻", width=2, command=self._refresh_folders).grid(row=1, column=2)
        save_frame.columnconfigure(1, weight=1)
        # Load folders in background after UI is ready
        self.root.after(500, self._refresh_folders)

        action_frame = tk.Frame(self.root)
        action_frame.pack(fill="x", **pad)
        tk.Button(action_frame, text="新建笔记", command=self._save_new_note).pack(side="left")
        tk.Button(action_frame, text="追加到已有笔记", command=self._append_note).pack(side="left", padx=4)
        tk.Button(action_frame, text="清空，处理下一批", command=self._reset,
                  fg="gray").pack(side="right")

    # ── Image input handlers ───────────────────────────────────
    def _add_images(self, paths: list[str]):
        valid_exts = SUPPORTED_EXTS
        added = 0
        for p in paths:
            p = p.strip()
            if p.startswith("{") and p.endswith("}"):
                p = p[1:-1]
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

    def _on_drop(self, event):
        # tkinterdnd2 gives space-separated paths, braces around paths with spaces
        raw = event.data
        # Split on spaces but respect brace groups
        paths = re.findall(r'\{[^}]+\}|\S+', raw)
        self._add_images(paths)

    def _choose_files(self):
        paths = filedialog.askopenfilenames(
            title="选择图片",
            filetypes=[("图片文件", "*.jpg *.jpeg *.png *.gif *.webp"), ("所有文件", "*.*")]
        )
        self._add_images(list(paths))

    # ── Process handler ────────────────────────────────────────
    def _process(self):
        if not self.image_paths:
            messagebox.showwarning("无图片", "请先添加至少一张图片。")
            return

        self.process_btn.config(state="disabled")
        self.status_var.set("识别中…")
        self.root.update_idletasks()

        def worker():
            try:
                raw = ocr_images(self.image_paths)
            except Exception as e:
                err_msg = str(e)
                self.root.after(0, lambda: self._on_process_error(f"OCR 失败：{err_msg}"))
                return

            self.raw_text = raw
            self.root.after(0, lambda: self._update_raw_tab(raw))
            self.root.after(0, lambda: self.status_var.set("分析中…"))
            self.root.update_idletasks()  # flush pending UI updates before analysis

            try:
                result = analyze_text(raw)
                self.analysis = result
                self.root.after(0, lambda: self._update_analysis_ui(result))
            except Exception as e:
                err_msg = str(e)
                self.root.after(0, lambda: self._on_analysis_error(err_msg, raw))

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
        self.process_btn.config(state="normal")

    def _on_process_error(self, msg: str):
        self.process_btn.config(state="normal")
        self.status_var.set("识别失败")
        messagebox.showerror("识别失败", msg)

    def _on_analysis_error(self, msg: str, raw: str):
        self.cleaned_text.delete("1.0", "end")
        self.cleaned_text.insert("1.0", raw)
        self.lbl_category.config(text="类型：—")
        self.lbl_summary.config(text="摘要：分析失败，请手动填写标题")
        self.status_var.set("分析失败，已显示原始文字")
        self.process_btn.config(state="normal")
        messagebox.showwarning("分析失败", f"Claude 分析未成功，已回退到原始文字。\n\n{msg}")

    def _refresh_folders(self):
        """Load Notes folders into the Combobox in background."""
        import threading
        def load():
            try:
                folders = get_folder_names()
                self.root.after(0, lambda: self.folder_combo.config(values=folders))
            except Exception:
                pass
        threading.Thread(target=load, daemon=True).start()

    def _reset(self):
        """Clear everything and prepare for the next batch."""
        self.image_paths.clear()
        self.thumb_refs.clear()
        self._refresh_thumbs()
        self.raw_text = ""
        self.analysis = {}
        self.raw_text_widget.delete("1.0", "end")
        self.cleaned_text.delete("1.0", "end")
        self.lbl_category.config(text="类型：—")
        self.lbl_summary.config(text="摘要：—")
        self.title_var.set("")
        self.folder_var.set("")
        self.process_btn.config(state="normal")
        self.status_var.set("就绪")

    # ── Save handlers ──────────────────────────────────────────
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
        # Remove leading heading line (Notes already shows the title separately)
        lines = content.splitlines()
        if lines and lines[0].startswith("#"):
            content = "\n".join(lines[1:]).lstrip("\n")
        try:
            create_note(title, content, folder)
            self.status_var.set(f"已保存：{title}")
            messagebox.showinfo("保存成功", f"笔记「{title}」已保存到 Notes。")
        except Exception as e:
            messagebox.showerror("保存失败", f"写入 Notes 失败：\n{e}\n\n内容已保留在文本框，可手动复制。")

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
            confirm_btn.config(state="disabled")
            chosen.set(names[sel[0]])
            dialog.destroy()

        confirm_btn = tk.Button(dialog, text="确认追加", command=on_confirm)
        confirm_btn.pack(pady=(4, 12))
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


if __name__ == "__main__":
    check_env()
    App()
