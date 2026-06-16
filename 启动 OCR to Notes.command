#!/bin/bash
source ~/.claude_env
cd "$(dirname "$0")"
/opt/homebrew/bin/python3.12 ocr_to_notes.py
