"""Telegram -> Antigravity CLI (agy) bridge.

Only the allowed Telegram user can send commands. Each message is run as
`agy -p "<message>"` inside WORKDIR and the result is sent back.

Commands in Telegram:
  /new    start a fresh conversation (the next message does not continue the old one)
Anything else is sent to Antigravity as a prompt.

A photo (product image) with a caption runs the flow-ghep-anh skill: Antigravity puts
the product on a model in Google Flow and writes a Facebook post; the bot then sends
the 2K image back as a file.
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
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_env(path):
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():  # -sig: PowerShell may add a BOM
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
SKILL_FILE = HERE / ".agents" / "skills" / "flow-ghep-anh" / "SKILL.md"
INBOX = WORKDIR / "inbox"  # product photos from Telegram
OUTDIR = WORKDIR / "out"   # fallback images
DOWNLOADS = Path(os.path.expandvars(ENV.get("DOWNLOADS_DIR") or r"%USERPROFILE%\Downloads"))
FLOW_TOOL_URL = ENV.get("FLOW_TOOL_URL", "")  # the user's own copy of the Vy Pipeline tool
FLOW_MODELS_PROJECT = ENV.get("FLOW_MODELS_PROJECT") or "Dáng mẫu"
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


def send_document(chat_id, path, caption=""):
    """Upload a local file (keeps full quality, unlike sendPhoto)."""
    boundary = uuid.uuid4().hex
    path = Path(path)
    head = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{chat_id}\r\n"
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\n{caption}\r\n"
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; "
        f"filename=\"{path.name}\"\r\nContent-Type: application/octet-stream\r\n\r\n"
    ).encode("utf-8")
    body = head + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(API + "sendDocument", data=body, headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode())


def save_tg_file(file_id):
    """Download a Telegram file into INBOX with a unique, time-based name."""
    fp = tg("getFile", file_id=file_id)["result"]["file_path"]
    INBOX.mkdir(parents=True, exist_ok=True)
    dest = INBOX / (time.strftime("sp-%Y%m%d-%H%M%S") + (Path(fp).suffix or ".jpg"))
    with urllib.request.urlopen(f"https://api.telegram.org/file/bot{TOKEN}/{fp}", timeout=120) as r:
        dest.write_bytes(r.read())
    return dest


def flow_prompt(photo, text):
    skill = SKILL_FILE.read_text(encoding="utf-8")
    return ("Làm đúng theo skill dưới đây.\n\n<skill>\n" + skill + "\n</skill>\n\n"
            "Cấu hình:\n"
            f"FLOW_TOOL_URL={FLOW_TOOL_URL}\n"
            f"FLOW_MODELS_PROJECT={FLOW_MODELS_PROJECT}\n\n"
            f"Ảnh sản phẩm (file trên máy): {photo}\n"
            f"Yêu cầu của người dùng:\n{text.strip() or '(không ghi gì)'}")


def find_2k(image_id, since, wait=90):
    """Flow saves the 2K download as <title>_<first 8 chars of id>_2K.png in Downloads."""
    key = image_id[:8]
    end = time.time() + wait
    while time.time() < end:
        hits = [p for p in DOWNLOADS.glob(f"*{key}*_2K.*")
                if p.suffix != ".crdownload" and p.stat().st_mtime >= since - 5]
        if hits:
            time.sleep(2)  # let Chrome finish writing
            return max(hits, key=lambda p: p.stat().st_mtime)
        time.sleep(3)
    return None


def deliver(chat_id, reply, since):
    """Send agy's text, then the images named by its FILE / IMAGE_ID / IMAGE_URL lines.

    IMAGE_ID / IMAGE_URL come in pairs, one pair per image, in order."""
    keep, files, images = [], [], []  # images: [[id, url], ...]
    for line in reply.splitlines():
        s = line.strip().strip("`")
        if s.startswith("FILE:"):
            files.append(Path(s[5:].strip()))
        elif s.startswith("IMAGE_ID:"):
            images.append([s[9:].strip(), ""])
        elif s.startswith("IMAGE_URL:"):
            if images and not images[-1][1]:
                images[-1][1] = s[10:].strip()
            else:
                images.append(["", s[10:].strip()])
        else:
            keep.append(line)
    send(chat_id, "\n".join(keep))
    files = [f for f in files if f.is_file()]
    previews, missing = 0, 0
    for image_id, image_url in images:
        if image_id and any(image_id[:8] in f.name for f in files):
            continue  # already given as FILE
        found = find_2k(image_id, since) if image_id else None
        if found:
            files.append(found)
            continue
        try:
            OUTDIR.mkdir(parents=True, exist_ok=True)
            dest = OUTDIR / f"{image_id[:8] or int(time.time() * 1000)}.png"
            with urllib.request.urlopen(image_url, timeout=120) as r:
                dest.write_bytes(r.read())
            files.append(dest)
            previews += 1
        except Exception as e:
            print("Tải ảnh dự phòng lỗi:", e)
            missing += 1
    if previews:
        send(chat_id, f"⚠️ {previews} ảnh không có bản 2K, gửi bản xem trước (768×1376).")
    if missing:
        send(chat_id, f"⚠️ {missing} ảnh đã tạo trên Flow nhưng bot không lấy được file về.")
    for f in files:
        try:
            send_document(chat_id, f)
        except Exception as e:
            send(chat_id, f"⚠️ Gửi file lỗi: {f.name} ({e})")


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
            text = msg.get("text") or msg.get("caption") or ""
            sender = str((msg.get("from") or {}).get("id", ""))
            chat_id = (msg.get("chat") or {}).get("id")
            doc = msg.get("document") or {}
            photo_id = (msg["photo"][-1]["file_id"] if msg.get("photo")
                        else doc.get("file_id") if str(doc.get("mime_type", "")).startswith("image/")
                        else None)
            if not chat_id or not (text or photo_id):
                continue
            if sender not in ALLOWED:
                print("Bỏ qua tin từ người lạ:", sender)
                continue
            if photo_id:  # product photo -> Google Flow skill
                if not FLOW_TOOL_URL:
                    send(chat_id, "⚠️ Chưa cấu hình Google Flow. Thêm dòng FLOW_TOOL_URL=<link công cụ "
                                  "Vy Pipeline của bạn> vào file .env rồi chạy start.ps1 (xem README).")
                    continue
                try:
                    photo = save_tg_file(photo_id)
                except Exception as e:
                    send(chat_id, f"⚠️ Không tải được ảnh từ Telegram: {e}")
                    continue
                print("Nhận ảnh:", photo.name, text[:80])
                send(chat_id, "⏳ Đang ghép ảnh trên Google Flow (khoảng 1–2 phút mỗi ảnh)...")
                started = time.time()
                reply = run_agy(flow_prompt(photo, text), False)  # fresh conversation per product
                continue_conv = True  # follow-up text (e.g. "viết lại bài") continues this job
                deliver(chat_id, reply, started)
                continue
            if text.strip() in ("/start", "/help"):
                send(chat_id, "Nhắn yêu cầu, mình sẽ chuyển cho Antigravity.\n"
                              "Gửi ẢNH sản phẩm kèm chú thích để ghép mẫu trên Google Flow, ví dụ:\n"
                              "mẫu: nu fix 1\nsố ảnh: 2\ntên: Áo thun nam cổ tròn\nlink: https://s.shopee.vn/xxxx\n"
                              "Nhiều mẫu: mẫu: nu fix 1, nu fix 2 (mỗi mẫu 1 ảnh). Tối đa 6 ảnh.\n"
                              "/new — bắt đầu cuộc trò chuyện mới")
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
