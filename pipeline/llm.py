"""Runs Claude Code headless (`claude -p`). In CI it authenticates with CLAUDE_CODE_OAUTH_TOKEN,
which bills against the Claude subscription instead of a pay-per-token API key."""
import json
import re
import shutil
import subprocess

from .config import ROOT

DEFAULT_TOOLS = "WebSearch,WebFetch,Read,Write,Edit"


def run_claude(prompt: str, allowed_tools: str = DEFAULT_TOOLS, max_turns: int = 60,
               model: str | None = None, timeout_s: int = 3600) -> str:
    if not shutil.which("claude"):
        raise RuntimeError("Claude Code CLI not found. Install with: npm i -g @anthropic-ai/claude-code")
    cmd = [
        "claude", "-p", prompt,
        "--output-format", "json",
        "--max-turns", str(max_turns),
        "--allowedTools", allowed_tools,
        "--permission-mode", "acceptEdits",
    ]
    if model:
        cmd += ["--model", model]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout_s)
    if proc.returncode != 0:
        raise RuntimeError(f"claude exited {proc.returncode}: {proc.stderr[-2000:]}")
    try:
        payload = json.loads(proc.stdout)
        return payload.get("result", "")
    except json.JSONDecodeError:
        return proc.stdout


def extract_json(text: str) -> dict:
    """Pull the first top-level JSON object out of a model reply."""
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fenced:
        text = fenced.group(1)
    start = text.find("{")
    if start < 0:
        raise ValueError("No JSON object in model reply")
    depth = 0
    in_str = False
    esc = False
    for i, ch in enumerate(text[start:], start):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    raise ValueError("Unbalanced JSON in model reply")


def render_prompt(name: str, **values) -> str:
    from .config import PROMPTS_DIR
    text = (PROMPTS_DIR / f"{name}.md").read_text()
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", str(v))
    return text
