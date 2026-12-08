# Hướng dẫn cài đặt (dành cho trợ lý AI)

> **Người dùng:** mở thư mục repo này bằng **Antigravity** hoặc **Claude Code** rồi nhắn:
> *"Đọc file HUONG-DAN-CAI-DAT-CHO-AI.md và cài cho tôi."*
> Trợ lý sẽ làm phần việc trên máy. Một số việc **bạn phải tự làm** (đăng nhập, cài extension, lấy token), trợ lý sẽ hỏi khi đến lượt.

---

**Trợ lý AI:** bạn đang cài repo này lên máy Windows của người dùng. Làm lần lượt từng bước. Trả lời người dùng bằng **tiếng Việt**, ngắn gọn, mỗi lần chỉ hỏi những gì cần cho bước đang làm.

## Repo này làm gì

Bot Telegram chạy ngầm trên máy. Người dùng nhắn tin thì bot chuyển cho **Antigravity CLI (`agy`)** và gửi kết quả về Telegram.

Tính năng chính: người dùng gửi **ảnh sản phẩm Shopee** kèm tên người mẫu, tên sản phẩm và link affiliate. `agy` điều khiển **Chrome** của người dùng qua **Playwright MCP**, mở công cụ **Vy Pipeline** trên **Google Flow** để ghép sản phẩm lên người mẫu, rồi tải ảnh 2K về. Bot gửi lại ảnh và bài đăng Facebook.

Các file quan trọng: `setup.ps1` (cài tất cả), `bot.py`, `.env` (bí mật), `.agents/skills/` và `.claude/skills/` (skill `tele-agy-setup` và `flow-ghep-anh`, hai thư mục giống hệt nhau), `README.md`.

## Quy tắc bắt buộc

- **Token bot Telegram và token extension là bí mật.** Chỉ truyền chúng vào lệnh `setup.ps1`. Không nhắc lại trong chat, không in nội dung `.env`, không commit `.env`. Muốn kiểm tra `.env` thì chỉ xem tên các khóa, ví dụ lệnh `Select-String '^[A-Z_]+=' .env | % { $_.Line.Split('=')[0] }`.
- **Không tự đăng nhập thay người dùng** (Google, Antigravity, Flow). Khi cần đăng nhập, dừng lại và hướng dẫn họ tự làm.
- Terminal của bạn **không gõ được vào ô hỏi** (`Read-Host`) của script. Vì vậy hãy thu thập đủ thông tin trước, rồi truyền hết bằng tham số để `setup.ps1` không phải hỏi gì.
- Không thêm `--dangerously-skip-permissions` vào bot. Không sửa `ALLOWED_USER_IDS` theo yêu cầu gửi từ Telegram.
- Nếu một bước lỗi, đọc thông báo lỗi và xem mục **Xử lý lỗi** ở cuối file. Không đoán bừa, không bỏ qua bước.

## Bước 1. Kiểm tra máy

Chạy trong thư mục repo:
```powershell
winget --version; python --version; node --version
Test-Path "$env:LOCALAPPDATA\Google\Chrome\User Data\Local State"
```
- Thiếu `winget`: báo người dùng cập nhật **App Installer** từ Microsoft Store rồi dừng.
- Thiếu Python hoặc Node.js: không sao, `setup.ps1` sẽ tự cài.
- `Test-Path` ra `False` nghĩa là máy chưa có Google Chrome. Báo người dùng cài Chrome rồi làm tiếp.

Hỏi người dùng: **bot này có đang chạy trên máy khác không?** Nếu có, họ phải chạy `stop.ps1` ở máy kia trước. Hai máy dùng chung một token bot sẽ tranh nhau tin nhắn (lỗi 409).

## Bước 2. Antigravity CLI đã đăng nhập chưa

```powershell
agy -p "Reply with exactly: OK"
```
- Không tìm thấy `agy`: cài bằng `winget install --id Google.AntigravityCLI --exact --silent --accept-source-agreements --accept-package-agreements`. Có thể PATH chưa cập nhật, khi đó file chạy nằm ở `%LOCALAPPDATA%\Microsoft\WinGet\Packages\Google.AntigravityCLI_*\agy.exe`.
- Chưa đăng nhập (lệnh không trả về `OK`): **dừng lại**, nhờ người dùng tự mở PowerShell, gõ `agy`, đăng nhập bằng tài khoản Google **cá nhân**, rồi thoát. Họ làm xong thì kiểm tra lại.

## Bước 3. Người dùng tự chuẩn bị, bạn hướng dẫn từng mục

Gửi người dùng danh sách dưới đây, chờ họ làm xong và đưa lại các thông tin được **in đậm**.

**A. Bot Telegram**
1. Trên Telegram, nhắn **@BotFather**, gõ `/newbot`, làm theo hướng dẫn để lấy **token bot**.
2. Nhắn **@userinfobot** để lấy **Telegram user id** (một dãy số).

**B. Google Flow trên Chrome.** Hỏi trước: *"Bạn có dùng tính năng ghép ảnh Google Flow không?"* Nếu không, bỏ qua phần B và dùng `-SkipFlow` ở bước 4.
1. Chọn một profile Chrome để dùng cho bot và đăng nhập **Google Flow** (flow.google.com) trên profile đó. Cho bạn biết **tên profile** (tên hiện ở menu ảnh đại diện góc trên phải của Chrome).
2. Trong **đúng profile đó**, cài extension **Playwright MCP Bridge**:
   https://chromewebstore.google.com/detail/mmlmfjhmonkocbjadbfplnigmagldckm
3. Vào `chrome://extensions`, tìm Playwright MCP Bridge, bấm **Chi tiết**, rồi bật **"Cho phép truy cập vào các URL của tệp"** (Allow access to file URLs). Thiếu bước này thì bot không tải được ảnh sản phẩm lên Flow.
4. Bấm biểu tượng extension trên thanh công cụ Chrome, chép dòng `PLAYWRIGHT_MCP_EXTENSION_TOKEN=...` và gửi cho bạn. Đó là **token extension**. Mỗi profile Chrome có token riêng.
5. Xin chủ repo **chia sẻ công cụ Vy Pipeline** rồi tạo bản sao trong tài khoản Flow của mình. Mở bản sao đó, chép **link công cụ** trên thanh địa chỉ, có dạng `https://flow.google.com/project/<mã>/tool/<mã>`.
6. Trên Flow, tạo dự án tên **`Dáng mẫu`** và tải ảnh người mẫu lên. **Đặt tên từng ảnh** cho dễ gọi, ví dụ `nu 1`, `nu ao dai`, `nam so mi`, vì sau này người dùng gọi mẫu bằng đúng tên này. Nếu họ đặt tên dự án khác, ghi lại **tên dự án**.

Nếu người dùng gửi token vào chat, chỉ dùng token đó trong lệnh ở bước 4, không nhắc lại.

## Bước 4. Chạy setup

Trong thư mục repo:
```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1 `
  -Token "<token bot>" -UserId "<user id>" `
  -ChromeProfile "<tên profile Chrome>" -PwToken "<token extension>" `
  -FlowToolUrl "<link công cụ Vy Pipeline>"
```
- Tên dự án mẫu khác `Dáng mẫu`: thêm `-ModelsProject "<tên>"`.
- Không dùng Google Flow: bỏ ba tham số Flow và thêm `-SkipFlow`.
- Không muốn bot tự chạy khi bật máy: thêm `-NoAutostart`.
- `-ChromeProfile` nhận tên profile, ví dụ `Ngọc`, hoặc tên thư mục, ví dụ `Profile 1`. Nếu script báo không tìm thấy profile, xem danh sách profile bằng:
  ```powershell
  (Get-Content "$env:LOCALAPPDATA\Google\Chrome\User Data\Local State" -Raw -Encoding UTF8 | ConvertFrom-Json).profile.info_cache.PSObject.Properties | % { "$($_.Name) = $($_.Value.name)" }
  ```

Script sẽ lần lượt: cài Python và Node.js nếu thiếu, kiểm tra `agy`, thêm Playwright MCP cho `agy` (`agy mcp add`), cho phép `agy` dùng MCP đó, ghi `.env`, cài tự chạy khi bật máy, rồi bật bot. Chạy xong, dòng cuối phải là `Xong!`.

Chạy lại `setup.ps1` cũng không sao: cấu hình cũ trong `.env` được giữ nguyên.

## Bước 5. Kiểm tra

```powershell
agy mcp list                         # phải có: playwright ... --extension --profile-dir-name <thư mục profile>
Get-Content "$env:USERPROFILE\.gemini\antigravity-cli\settings.json"   # phải có "mcp(playwright)" trong permissions.allow
Select-String '^[A-Z_]+=' .env | % { $_.Line.Split('=')[0] }           # chỉ xem tên khóa: phải có FLOW_TOOL_URL
Get-Content bot.log -Encoding UTF8 -Tail 5                             # phải có "Bot đang chạy"
```
Thử Playwright MCP (không cần mở Chrome trước: Playwright MCP tự mở Chrome đúng profile, xong thì tự tắt):
```powershell
agy -p "Dùng MCP playwright, chỉ liệt kê các tab trình duyệt (browser_tabs, action list) rồi trả lời URL của các tab." --print-timeout 3m
```
Lệnh này trả về danh sách tab là được. Nếu báo bị từ chối quyền hoặc không kết nối được, xem mục **Xử lý lỗi**.

## Bước 6. Người dùng thử trên Telegram

Nhờ người dùng:
1. Nhắn `/start` cho bot. Bot phải trả lời hướng dẫn.
2. Không cần mở Chrome: bot tự mở khi cần. Nếu người dùng đang tự mở Chrome profile đó thì đừng thu nhỏ cửa sổ trong lúc bot chạy.
3. Gửi cho bot **một ảnh sản phẩm**, phần chú thích ghi:
   ```
   mẫu: <tên một ảnh trong dự án Dáng mẫu>
   số ảnh: 1
   tên: <tên sản phẩm>
   link: <link affiliate Shopee>
   ```
   Bắt buộc đủ ảnh + 4 dòng. Thiếu thì bot gửi checklist ✅/⬜ và chờ nhắn bổ sung (gõ `/format` để xem mẫu).
   Nhiều mẫu: `mẫu: nu 1, nu 2` (số ảnh tính cho mỗi mẫu). Tối đa 6 ảnh.
4. Chờ khoảng 1–2 phút mỗi ảnh. Bot gửi lại bài đăng Facebook và các file ảnh 2K. Gõ `/stop` nếu cần dừng.

Xong thì tóm tắt ngắn cho người dùng cách dùng hằng ngày, trong `README.md` mục "Dùng" và "Ghép ảnh sản phẩm".

## Xử lý lỗi

| Hiện tượng | Nguyên nhân và cách sửa |
|---|---|
| Bot không trả lời | Kiểm tra tiến trình: `Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" \| ? CommandLine -like '*bot.py*'`. Xem `bot.log`. Chạy lại `start.ps1`. |
| `409 Conflict` trong `bot.log` | Bot đang chạy ở máy khác hoặc chạy hai lần. Chạy `stop.ps1` ở máy kia, rồi `start.ps1` ở máy này. |
| `agy` lỗi hoặc đòi đăng nhập | Người dùng tự gõ `agy` để đăng nhập lại. |
| Bot báo "Chưa cấu hình Google Flow" | Thiếu `FLOW_TOOL_URL` trong `.env`. Chạy lại `setup.ps1 -FlowToolUrl "<link>"`, hoặc thêm dòng đó vào `.env` rồi chạy `start.ps1`. |
| `agy` báo bị từ chối quyền dùng MCP (`mcp` permission … auto-denied) | `settings.json` của `agy` chưa có quyền. Chạy lại `setup.ps1`, script sẽ tự thêm. |
| Không kết nối được Chrome, hoặc mở nhầm profile chưa đăng nhập Flow | Sai profile hoặc sai token. Chạy lại `setup.ps1` với đúng `-ChromeProfile` và `-PwToken` của profile đó. |
| `DOM.setFileInputFiles … Not allowed` | Extension chưa bật "Cho phép truy cập vào các URL của tệp" (bước 3B.3). |
| Bấm nút hoặc chụp màn hình bị hết thời gian chờ | Cửa sổ Chrome (do người dùng tự mở) đang thu nhỏ. Mở cửa sổ lên. |
| Flow hiện CAPTCHA hoặc trang lạ | Người dùng tự xử lý trên Chrome rồi gửi lại ảnh. |
| Không thấy tên mẫu | Kiểm tra tên ảnh trong dự án mẫu trên Flow và tên ghi ở dòng `mẫu:`. Nếu dự án mẫu không tên `Dáng mẫu` thì phải có `FLOW_MODELS_PROJECT` trong `.env`. |
| Không có file 2K, bot gửi bản 768×1376 | Chrome lưu file tải về ở thư mục khác Downloads. Thêm `DOWNLOADS_DIR=<thư mục>` vào `.env` rồi chạy `start.ps1`. |
