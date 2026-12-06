# tele-antigravity-shopee-affiliate

Nhắn tin cho bot Telegram → máy tính chạy Antigravity CLI (`agy`) → bot gửi kết quả về Telegram.

```
Telegram  →  bot.py (chạy ngầm trên máy)  →  agy -p "<tin nhắn>"  →  kết quả  →  Telegram
```

- Chỉ nhận lệnh từ Telegram ID của chủ bot, tin của người khác bị bỏ qua.
- Antigravity chỉ làm việc trong thư mục `workspace/`.
- Bot chạy ngầm (không có cửa sổ) và tự chạy khi bật máy.

## Yêu cầu
- Windows 10/11 có `winget`
- Tài khoản Google (dùng cho Antigravity)
- Một bot Telegram: nhắn @BotFather → `/newbot` → lấy token

## Cài trên máy mới
```powershell
git clone <địa chỉ repo này>
cd tele-antigravity-shopee-affiliate
powershell -ExecutionPolicy Bypass -File setup.ps1
```
Script sẽ:
1. Cài Python và Antigravity CLI nếu máy chưa có.
2. Mở `agy` để bạn đăng nhập tài khoản Google, nếu chưa đăng nhập.
3. Hỏi token bot, rồi bảo bạn nhắn một tin cho bot để lấy Telegram ID của bạn.
4. Lưu cấu hình vào `.env`, cài tự chạy khi bật máy, rồi chạy bot.

**Nhờ trợ lý AI cài:** mở thư mục repo bằng **Antigravity** (skill ở `.agents/skills/`) hoặc **Claude Code** (skill ở `.claude/skills/`) rồi nói "cài bot tele-agy". Trợ lý sẽ hỏi token và Telegram ID rồi chạy cài. Nếu `agy` chưa đăng nhập, bạn phải tự gõ `agy` để đăng nhập một lần.

## Dùng
| Trên Telegram | Tác dụng |
|---|---|
| Nhắn bất kỳ | Gửi yêu cầu cho Antigravity (nối tiếp cuộc trò chuyện) |
| `/new` | Bắt đầu cuộc trò chuyện mới |

## Quản lý
| Lệnh | Tác dụng |
|---|---|
| `start.ps1` | Bật hoặc khởi động lại bot |
| `stop.ps1` | Tắt bot |
| `uninstall.ps1` | Tắt bot và bỏ tự chạy khi bật máy |
| `bot.log` | Nhật ký tin đã nhận và lỗi |

## ⚠️ Lưu ý
- **Mỗi lúc chỉ chạy bot trên một máy.** Trước khi chuyển máy, chạy `stop.ps1` ở máy cũ.
- **Máy tắt hoặc ngủ thì bot ngừng.** Tin nhắn được Telegram giữ tối đa 24 giờ, bot chạy lại sẽ xử lý.
- **Không đưa `.env` lên GitHub** (đã có trong `.gitignore`). Lỡ lộ token thì nhắn @BotFather → `/revoke`.
- Nên để repo ở chế độ **Private**.
