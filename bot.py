"""Telegram -> Antigravity CLI (agy) bridge.

Only the allowed Telegram user can send commands. Each message is run as
`agy -p "<message>"` inside WORKDIR and the result is sent back.

Commands in Telegram:
  /format show the caption template for a product photo (fixed text, no agy call)
  /stop   stop the running job (kills agy) and clear the queue
  /huy    drop a product photo that is waiting for missing caption lines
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
import queue
import re
import threading
import time
import unicodedata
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
PENDING_FILE = WORKDIR / "pending.json"  # half-filled product jobs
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


FORMAT_HELP = (
    "📸 Gửi 1 ẢNH sản phẩm, phần chú thích ghi:\n\n"
    "mẫu: (tên ảnh mẫu trong dự án Dáng mẫu)\n"
    "số ảnh: (số ảnh cho mỗi mẫu)\n"
    "tên: (tên sản phẩm)\n"
    "link: (link Shopee)\n\n"
    "• Bắt buộc đủ ảnh + 4 dòng. Gửi riêng từng phần cũng được (vd nhắn 2 = số ảnh), "
    "bot sẽ nhắc phần còn thiếu, /huy để hủy\n"
    "• Nhiều mẫu: mẫu: nu fix 1, nu fix 2\n"
    "• Số ảnh tính cho MỖI mẫu, tổng tối đa 6 ảnh/lần\n\n"
    "Mẫu để copy 👇"
)
FORMAT_TEMPLATE = "mẫu: nu fix 1\nsố ảnh: 1\ntên: Áo thun nam cổ tròn\nlink: https://s.shopee.vn/xxxx"
COMMANDS = [
    {"command": "format", "description": "Mẫu chú thích khi gửi ảnh sản phẩm"},
    {"command": "stop", "description": "Dừng việc đang chạy"},
    {"command": "huy", "description": "Bỏ ảnh đang chờ bổ sung thông tin"},
    {"command": "new", "description": "Bắt đầu cuộc trò chuyện mới"},
    {"command": "help", "description": "Hướng dẫn dùng bot"},
]


MAX_IMAGES = 6


def _plain(s):
    """Lowercase, no Vietnamese accents: 'Số ảnh' -> 'so anh'."""
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").lower().split())


PENDING_MIN = 30  # a photo waiting for its missing lines is dropped after this
# The four required caption lines: key (accent-less) -> (label, example line)
FIELDS = {
    "mau": ("mẫu", "mẫu: nu fix 1"),
    "so anh": ("số ảnh", "số ảnh: 1"),
    "ten": ("tên", "tên: Áo thun nam cổ tròn"),
    "link": ("link", "link: https://s.shopee.vn/xxxx"),
}


# Accepted ways to write each line name (accent-less, longest first)
ALIASES = [("ten san pham", "ten"), ("so luong anh", "so anh"), ("so anh", "so anh"), ("ten sp", "ten"),
           ("mau", "mau"), ("ten", "ten"), ("link", "link")]
SEP = re.compile(r"^\s*(?::|=|-|\bla\b|\blà\b)?\s*", re.IGNORECASE)


def _split_key(line):
    """'Số ảnh là 2' / 'số ảnh: 2' / 'so anh = 2' / 'số ảnh 2' -> ('so anh', '2'); else (None, None)."""
    for i in range(min(len(line), 20), 0, -1):  # longest name first: "tên sản phẩm" before "tên"
        if i < len(line) and line[i].isalnum():
            continue  # a key must end at a word boundary
        head = _plain(line[:i])
        for alias, key in ALIASES:
            if head == alias:
                return key, SEP.sub("", line[i:], count=1).strip()
    return None, None


def parse_fields(text):
    """Read 'mẫu', 'số ảnh', 'tên', 'link' lines (accents/case optional; ':', '=', 'là' or a space).

    A bare line starting with http counts as the link."""
    fields = {}
    for line in text.splitlines():
        line = line.strip().strip("-•* ")
        if line.lower().startswith(("http://", "https://")):
            fields.setdefault("link", line)
            continue
        key, val = _split_key(line)
        if key and val:
            fields.setdefault(key, val)
    return fields


def check_fields(fields):
    """Return [(key, problem)] for a product caption; empty list means all four lines are OK."""
    models = [m for m in (x.strip() for x in fields.get("mau", "").split(",")) if m]
    count = fields.get("so anh", "")
    link = fields.get("link", "")
    problems = []
    if not models:
        problems.append(("mau", "mẫu: chưa có tên ảnh mẫu"))
    if not count:
        problems.append(("so anh", "số ảnh: chưa có"))
    elif not count.isdigit() or int(count) < 1:
        problems.append(("so anh", f"số ảnh: phải là số từ 1 trở lên (bạn ghi \"{count}\")"))
    if not fields.get("ten"):
        problems.append(("ten", "tên: chưa có tên sản phẩm"))
    if not link:
        problems.append(("link", "link: chưa có link Shopee"))
    elif not link.lower().startswith(("http://", "https://")):
        problems.append(("link", f"link: phải bắt đầu bằng https:// (bạn ghi \"{link}\")"))
    if models and count.isdigit() and len(models) * int(count) > MAX_IMAGES:
        problems.append(("so anh", f"tổng {len(models)} mẫu × {count} ảnh = {len(models) * int(count)} "
                                   f"ảnh, tối đa {MAX_IMAGES} ảnh/lần"))
    return problems


def check_caption(text):
    return [p for _, p in check_fields(parse_fields(text))]


def caption_text(fields):
    return "\n".join(f"{FIELDS[k][0]}: {fields[k]}" for k in FIELDS if k in fields)


def ask_missing(chat_id, job, note=""):
    """Tell the user what is still missing for a waiting job (photo and/or caption lines)."""
    fields = job["fields"]
    problems = check_fields(fields)
    keys = list(dict.fromkeys(k for k, _ in problems))
    rows = ["✅ Ảnh sản phẩm" if job["photo"] else "⬜ Ảnh sản phẩm"]
    for k, (label, _) in FIELDS.items():
        label = label.capitalize()
        bad = [p for pk, p in problems if pk == k]
        if not bad:
            rows.append(f"✅ {label}: {fields[k]}")
        elif fields.get(k):  # given but wrong
            reason = bad[0].split(": ", 1)[1].split(" (bạn ghi")[0]
            rows.append(f"❌ {label}: {fields[k]} ← {reason}")
        else:
            rows.append(f"⬜ {label}")
    if len(keys) == 1:
        hint = "👉 Nhắn thẳng " + FIELDS[keys[0]][0]
    elif keys:
        hint = "👉 Nhắn các mục còn thiếu" + (" (số ảnh chỉ cần nhắn số)" if "so anh" in keys else "")
    else:
        hint = "👉 Gửi ảnh sản phẩm"
    send(chat_id, note + "\n".join(rows) + "\n\n" + hint + " · /huy để hủy")
    if keys:
        send(chat_id, "\n".join(FIELDS[k][1] for k in keys))  # template of the missing lines only


def load_pending():
    """Jobs waiting for a photo/lines survive a bot restart (kept in workspace/pending.json)."""
    try:
        data = json.loads(PENDING_FILE.read_text(encoding="utf-8"))
        return {int(c): {"photo": Path(j["photo"]) if j.get("photo") else None,
                         "fields": j.get("fields") or {}, "at": j.get("at", 0)} for c, j in data.items()}
    except Exception:
        return {}


def save_pending(pending):
    try:
        PENDING_FILE.write_text(json.dumps(
            {str(c): {"photo": str(j["photo"]) if j["photo"] else None, "fields": j["fields"], "at": j["at"]}
             for c, j in pending.items()}, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print("Không lưu được pending.json:", e)


def advance(chat_id, job, pending, note=""):
    """Run the job if photo + all four lines are there; else keep it waiting and ask.

    Returns True when Google Flow was run."""
    problems = check_fields(job["fields"])
    if problems or not job["photo"]:
        pending[chat_id] = job
        save_pending(pending)
        print("Còn thiếu:", "; ".join(["ảnh"] * (not job["photo"]) + [p for _, p in problems]))
        ask_missing(chat_id, job, note)
        return False
    pending.pop(chat_id, None)
    save_pending(pending)
    run_flow(chat_id, job["photo"], job["fields"])
    ask_more(chat_id)
    return True


ASKED_MORE = set()  # chats that were asked "Làm thêm sản phẩm?" and have not answered yet
YES_NO = {"co": True, "yes": True, "ok": True, "u": True, "uh": True, "lam tiep": True,
          "khong": False, "ko": False, "k": False, "no": False, "thoi": False}


def ask_more(chat_id):
    """Offer to queue another product while this one is being made."""
    ASKED_MORE.add(chat_id)
    tg("sendMessage", chat_id=chat_id, text="➕ Làm thêm sản phẩm khác không?",
       reply_markup=json.dumps({"inline_keyboard": [[
           {"text": "✅ Có", "callback_data": "more:yes"},
           {"text": "❌ Không", "callback_data": "more:no"}]]}))


def answer_more(chat_id, yes, pending):
    ASKED_MORE.discard(chat_id)
    if not yes:
        n = JOBS.qsize() + STATE["busy"]
        send(chat_id, f"👍 OK. Bot đang làm {n} sản phẩm, xong sẽ gửi kết quả từng cái." if n
             else "👍 OK.")
        return
    if chat_id in pending:  # already started the next product (e.g. sent its photo first)
        ask_missing(chat_id, pending[chat_id])
        return
    pending[chat_id] = {"photo": None, "fields": {}, "at": time.time()}
    save_pending(pending)
    send(chat_id, "📦 Sản phẩm tiếp theo: gửi ảnh kèm 4 dòng (hoặc gửi ảnh trước, bot hỏi tiếp)")
    send(chat_id, FORMAT_TEMPLATE)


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


# Antigravity runs in a worker thread, so the main loop keeps reading Telegram (/stop works mid-job).
JOBS = queue.Queue()  # (kind, chat_id, payload); kind = "flow" or "text"
STATE = {"proc": None, "busy": False, "stopped": False, "continue_conv": False}


def kill_tree(pid):
    """Kill agy and everything it started (MCP servers, the Chrome it opened)."""
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)


def run_agy(prompt, continue_conv):
    """Run agy; returns its text, or None if /stop killed it."""
    cmd = [AGY, "-p", prompt, "--print-timeout", f"{TIMEOUT_MIN}m"]
    if continue_conv:
        cmd.append("--continue")
    proc = subprocess.Popen(cmd, cwd=WORKDIR, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    STATE["proc"] = proc
    try:
        out, err = proc.communicate(timeout=TIMEOUT_MIN * 60 + 60)
    except subprocess.TimeoutExpired:
        kill_tree(proc.pid)
        proc.communicate()
        return f"⏱ Quá {TIMEOUT_MIN} phút, đã dừng."
    finally:
        STATE["proc"] = None
    if STATE["stopped"]:
        return None
    out = (out or "").strip()
    if proc.returncode != 0:
        out += f"\n\n⚠️ agy lỗi (mã {proc.returncode}):\n{(err or '').strip()[-1500:]}"
    return out


def worker():
    while True:
        kind, chat_id, payload = JOBS.get()
        STATE.update(busy=True, stopped=False)
        try:
            if kind == "flow":
                photo, fields = payload
                name = fields.get("ten", "")[:60]
                send(chat_id, f"⏳ Đang ghép ảnh: {name}\n(khoảng 1–2 phút mỗi ảnh) /stop để dừng")
                started = time.time()
                reply = run_agy(flow_prompt(photo, caption_text(fields)), False)  # fresh conversation per product
                if reply is None:
                    send(chat_id, f"⛔ Đã dừng ghép ảnh: {name}")
                else:
                    made = re.search(r"^\W*(FILE|IMAGE_ID|IMAGE_URL):", reply, re.MULTILINE)
                    print("Xong ghép ảnh:" if made else "Ghép ảnh KHÔNG ra ảnh:", name)
                    send(chat_id, f"✅ Xong: {name}" if made else
                         f"⚠️ Chưa tạo được ảnh: {name}\nLý do ở tin dưới. Sửa xong thì gửi lại sản phẩm này.")
                    deliver(chat_id, reply, started)
            else:
                print("Nhận:", payload[:80])
                tg("sendChatAction", chat_id=chat_id, action="typing")
                send(chat_id, "⏳ Đang làm... /stop để dừng")
                reply = run_agy(payload, STATE["continue_conv"])
                send(chat_id, "⛔ Đã dừng." if reply is None else reply)
            # follow-up text (e.g. "viết lại bài") continues this job; after /stop start fresh,
            # so a stray message does not make Antigravity resume the stopped Flow work
            STATE["continue_conv"] = not STATE["stopped"]
        except Exception as e:
            print("Lỗi khi làm việc:", e)
            try:
                send(chat_id, f"⚠️ Lỗi: {e}")
            except Exception:
                pass
        finally:
            STATE["busy"] = False


def enqueue(chat_id, kind, payload):
    if STATE["busy"] or not JOBS.empty():
        send(chat_id, f"📥 Đã xếp hàng (đang có {JOBS.qsize() + STATE['busy']} việc trước). "
                      "/stop để dừng việc đang chạy.")
    JOBS.put((kind, chat_id, payload))


def stop_all(chat_id):
    dropped = 0
    while not JOBS.empty():
        try:
            JOBS.get_nowait()
            dropped += 1
        except queue.Empty:
            break
    extra = f" Bỏ {dropped} việc đang xếp hàng." if dropped else ""
    proc = STATE["proc"]
    if proc and STATE["busy"]:
        STATE["stopped"] = True
        send(chat_id, "🛑 Đang dừng việc hiện tại..." + extra)
        kill_tree(proc.pid)
    elif STATE["busy"]:
        send(chat_id, "Đang gửi kết quả, sắp xong rồi." + extra)
    else:
        send(chat_id, ("⛔" + extra) if dropped else "Không có việc nào đang chạy.")


def run_flow(chat_id, photo, fields):
    """Queue the Google Flow skill for one product."""
    enqueue(chat_id, "flow", (photo, fields))
    return True


def main():
    print(f"Bot đang chạy. Thư mục làm việc: {WORKDIR}")
    offset = 0
    threading.Thread(target=worker, daemon=True).start()
    pending = load_pending()  # chat_id -> job waiting for its photo / missing caption lines
    try:  # menu shown when typing "/" in Telegram
        tg("setMyCommands", commands=json.dumps(COMMANDS, ensure_ascii=False))
    except Exception as e:
        print("Không đăng ký được menu lệnh:", e)
    while True:
        try:
            res = tg("getUpdates", offset=offset, timeout=50)
        except Exception as e:  # network hiccup
            print("Lỗi mạng:", e)
            time.sleep(5)
            continue
        for upd in res.get("result", []):
            offset = upd["update_id"] + 1
            try:  # confirm now, so a restart mid-job does not run this message twice
                tg("getUpdates", offset=offset, timeout=0, limit=1)
            except Exception:
                pass
            cq = upd.get("callback_query")
            if cq:  # a button was pressed
                cq_chat = ((cq.get("message") or {}).get("chat") or {}).get("id")
                try:
                    tg("answerCallbackQuery", callback_query_id=cq["id"])
                    tg("editMessageReplyMarkup", chat_id=cq_chat,  # remove buttons: no double press
                       message_id=cq["message"]["message_id"], reply_markup=json.dumps({"inline_keyboard": []}))
                except Exception:
                    pass
                if str(cq["from"]["id"]) in ALLOWED and cq.get("data") in ("more:yes", "more:no"):
                    answer_more(cq_chat, cq["data"] == "more:yes", pending)
                continue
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
            wait = pending.get(chat_id)
            if wait and time.time() - wait["at"] > PENDING_MIN * 60:
                pending.pop(chat_id)  # too old: start over / treat text as a normal message
                save_pending(pending)
                wait = None
            if photo_id:  # product photo -> Google Flow skill
                ASKED_MORE.discard(chat_id)  # sending a photo answers "Làm thêm?" by itself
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
                note = ""
                if wait:  # job in progress: keep the lines typed so far, use this photo
                    job = wait
                    note = "🔄 Đã thay ảnh mới\n\n" if job["photo"] else ""
                    job["fields"].update(parse_fields(text))  # caption lines replace older ones
                else:
                    job = {"fields": parse_fields(text)}
                job.update(photo=photo, at=time.time())
                advance(chat_id, job, pending, note)
                continue
            cmd = text.strip().split("@")[0].lower()  # "/format@MyBot" in groups
            if cmd == "/format":  # show the template and open a job to fill step by step
                send(chat_id, FORMAT_HELP)
                send(chat_id, FORMAT_TEMPLATE)  # separate message: easy to copy whole
                if not wait:
                    pending[chat_id] = {"photo": None, "fields": {}, "at": time.time()}
                    save_pending(pending)
                continue
            if cmd in ("/stop", "/dung"):
                stop_all(chat_id)
                continue
            if cmd == "/huy":
                dropped = pending.pop(chat_id, None)
                save_pending(pending)
                if dropped:
                    send(chat_id, "🗑 Đã hủy, bot không chờ ảnh/thông tin nữa.")
                else:
                    send(chat_id, "Không có gì đang chờ.")
                continue
            if chat_id in ASKED_MORE and not wait and _plain(text).strip(".! ") in YES_NO:
                answer_more(chat_id, YES_NO[_plain(text).strip(".! ")], pending)
                continue
            if wait and not cmd.startswith("/"):
                new = parse_fields(text)
                if not new:  # bare answer without "key:" -> fill the field it obviously belongs to
                    missing = list(dict.fromkeys(k for k, _ in check_fields(wait["fields"])))
                    answer = text.strip()
                    if answer.isdigit():  # a bare number is always the image count (also to change it)
                        new = {"so anh": answer}
                    elif len(missing) == 1 and "\n" not in answer:
                        new = {missing[0]: answer}
                if not new:  # not caption lines: remind instead of sending to Antigravity
                    ask_missing(chat_id, wait, "⏳ Bot đang chờ thông tin sản phẩm\n\n")
                    continue
                wait["fields"].update(new)  # newer lines replace older ones
                wait["at"] = time.time()
                note = ""  # the checklist itself shows what was just filled in
                advance(chat_id, wait, pending, note)
                continue
            if text.strip() in ("/start", "/help"):
                send(chat_id, "Nhắn yêu cầu, mình sẽ chuyển cho Antigravity.\n"
                              "Gửi ẢNH sản phẩm kèm chú thích để ghép mẫu trên Google Flow, ví dụ:\n"
                              "mẫu: nu fix 1\nsố ảnh: 2\ntên: Áo thun nam cổ tròn\nlink: https://s.shopee.vn/xxxx\n"
                              "Bắt buộc đủ 4 dòng (thiếu thì nhắn tiếp). Nhiều mẫu: mẫu: nu fix 1, nu fix 2 "
                              "(số ảnh tính cho mỗi mẫu). Tối đa 6 ảnh.\n"
                              "/format — mẫu chú thích khi gửi ảnh\n"
                              "/huy — bỏ ảnh đang chờ bổ sung thông tin\n"
                              "/stop — dừng việc đang chạy (ghép ảnh, trả lời...)\n"
                              "/new — bắt đầu cuộc trò chuyện mới")
                continue
            if cmd == "/new":
                STATE["continue_conv"] = False
                send(chat_id, "🆕 Tin tiếp theo sẽ bắt đầu cuộc trò chuyện mới.")
                continue
            if re.fullmatch(r"/\w+", cmd):  # unknown command: never send it to Antigravity
                send(chat_id, f"Không có lệnh {cmd}. Các lệnh: "
                              + ", ".join("/" + c["command"] for c in COMMANDS))
                continue
            enqueue(chat_id, "text", text)


if __name__ == "__main__":
    main()
