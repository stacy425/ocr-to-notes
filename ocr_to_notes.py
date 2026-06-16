import base64
import json
import os
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox

from anthropic import Anthropic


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
    # Raises json.JSONDecodeError if model returns non-JSON despite instructions
    return json.loads(text)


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


def create_note(title: str, body: str, folder: str = "") -> None:
    """Create a new note. Creates folder if it doesn't exist."""
    safe_title = title.replace("\\", "\\\\").replace('"', '\\"')
    safe_body = body.replace("\\", "\\\\").replace('"', '\\"')
    if folder:
        safe_folder = folder.replace("\\", "\\\\").replace('"', '\\"')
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
    set body of theNote to (body of theNote) & return & return & "{safe_content}"
end tell'''
    run_applescript(script)


if __name__ == "__main__":
    check_env()
    print("env ok")
