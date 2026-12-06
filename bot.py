"""Telegram -> Antigravity CLI (agy) bridge.

Only the allowed Telegram user can send commands. Each message is run as
`agy -p "<message>"` inside WORKDIR and the result is sent back.

Commands in Telegram:
  /new    start a fresh conversation (the next message does not continue the old one)
Anything else is sent to Antigravity as a prompt.
"""
import json
import glob
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_env(path):
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


ENV = load_env(HERE / ".env")
TOKEN = ENV.get("TELEGRAM_BOT_TOKEN", "")
ALLOWED = {x.strip() for x in ENV.get("ALLOWED_USER_IDS", "").split(",") if x.strip()}
WORKDIR = Path(ENV.get("WORKDIR") or HERE / "workspace")


def find_agy():
    if ENV.get("AGY_PATH"):
        return ENV["AGY_PATH"]
    found = shutil.which("agy")
    if found:
        return found
    # winget installs here but PATH may not be refreshed for background processes
    hits = glob.glob(os.path.expandvars(
        r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Google.AntigravityCLI_*\agy.exe"))
    return hits[0] if hits else "agy"


AGY = find_agy()
TIMEOUT_MIN = int(ENV.get("TIMEOUT_MINUTES", "20"))

if not TOKEN or not ALLOWED:
    sys.exit("Thiếu TELEGRAM_BOT_TOKEN hoặc ALLOWED_USER_IDS trong .env")

API = f"https://api.telegram.org/bot{TOKEN}/"
WORKDIR.mkdir(parents=True, exist_ok=True)
LOG = HERE / "bot.log"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # hide agy console when run via pythonw


def print(*args):  # noqa: A001 - write to bot.log (pythonw has no console)
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(a) for a in args)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def tg(method, **params):
    data = urllib.parse.urlencode(params).encode()
    with urllib.request.urlopen(API + method, data=data, timeout=70) as r:
        return json.loads(r.read().decode())


def send(chat_id, text):
    text = text.strip() or "(không có nội dung trả về)"
    for i in range(0, len(text), 4000):  # Telegram limit is 4096 chars
        tg("sendMessage", chat_id=chat_id, text=text[i:i + 4000])


def run_agy(prompt, continue_conv):
    cmd = [AGY, "-p", prompt, "--print-timeout", f"{TIMEOUT_MIN}m"]
    if continue_conv:
        cmd.append("--continue")
    try:
        r = subprocess.run(cmd, cwd=WORKDIR, capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=TIMEOUT_MIN * 60 + 60, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return f"⏱ Quá {TIMEOUT_MIN} phút, đã dừng."
    out = r.stdout.strip()
    if r.returncode != 0:
        out += f"\n\n⚠️ agy lỗi (mã {r.returncode}):\n{r.stderr.strip()[-1500:]}"
    return out


def main():
    print(f"Bot đang chạy. Thư mục làm việc: {WORKDIR}")
    offset = 0
    continue_conv = False
    while True:
        try:
            res = tg("getUpdates", offset=offset, timeout=50)
        except Exception as e:  # network hiccup
            print("Lỗi mạng:", e)
            time.sleep(5)
            continue
        for upd in res.get("result", []):
            offset = upd["update_id"] + 1
            msg = upd.get("message") or {}
            text = msg.get("text")
            sender = str((msg.get("from") or {}).get("id", ""))
            chat_id = (msg.get("chat") or {}).get("id")
            if not text or not chat_id:
                continue
            if sender not in ALLOWED:
                print("Bỏ qua tin từ người lạ:", sender)
                continue
            if text.strip() in ("/start", "/help"):
                send(chat_id, "Nhắn yêu cầu, mình sẽ chuyển cho Antigravity.\n/new — bắt đầu cuộc trò chuyện mới")
                continue
            if text.strip() == "/new":
                continue_conv = False
                send(chat_id, "🆕 Tin tiếp theo sẽ bắt đầu cuộc trò chuyện mới.")
                continue
            print("Nhận:", text[:80])
            tg("sendChatAction", chat_id=chat_id, action="typing")
            send(chat_id, "⏳ Đang làm...")
            reply = run_agy(text, continue_conv)
            continue_conv = True
            send(chat_id, reply)


if __name__ == "__main__":
    main()
