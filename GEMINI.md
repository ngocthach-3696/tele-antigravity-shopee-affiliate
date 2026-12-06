---
description: Quy tắc tự chạy ngầm Telegram -> Google Antigravity CLI trên máy cá nhân và máy công ty
---

# Telegram → Google Antigravity CLI Rule

- **Mục tiêu bắt buộc:** Chỉ cần khởi động máy tính (máy công ty hoặc máy cá nhân) và đăng nhập Windows — **không cần mở VS Code hay Google Antigravity IDE** — là người dùng có thể nhắn tin qua Telegram bot để gọi trực tiếp Google Antigravity CLI (`agy`).
- **Cơ chế duy trì:**
  - Bot Telegram (`bot.py`) phải luôn được cấu hình tự chạy ngầm bằng `pythonw.exe` khi đăng nhập Windows (thông qua Startup shortcut `Tele-Antigravity bot.lnk` và/hoặc Scheduled Task).
  - Khi di chuyển thư mục dự án, cài lại, hoặc xử lý sự cố bot, luôn cập nhật đồng bộ đường dẫn ở `.env` (`WORKDIR`), Startup shortcut và Scheduled Task (nếu có) để đảm bảo cơ chế tự chạy ngầm không bị gãy.
