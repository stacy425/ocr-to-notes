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
