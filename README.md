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
- Nếu muốn dùng tính năng ghép ảnh: Google Chrome đã đăng nhập **Google Flow**, xem mục [Ghép ảnh sản phẩm](#ghép-ảnh-sản-phẩm-google-flow)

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
4. Cài phần ghép ảnh Google Flow (Node.js, Playwright MCP cho Antigravity). Script hỏi profile Chrome, token extension và link công cụ. Không cần thì thêm `-SkipFlow`.
5. Lưu cấu hình vào `.env`, cài tự chạy khi bật máy, rồi chạy bot.

**Nhờ trợ lý AI cài (khuyên dùng):** mở thư mục repo bằng **Antigravity** hoặc **Claude Code** rồi nhắn:
> Đọc file `HUONG-DAN-CAI-DAT-CHO-AI.md` và cài cho tôi.

Trợ lý sẽ làm từng bước, chỉ dừng lại để nhờ bạn làm những việc nó không làm thay được: đăng nhập `agy`, đăng nhập Google Flow, cài extension Chrome, lấy token. Hướng dẫn đầy đủ nằm trong [HUONG-DAN-CAI-DAT-CHO-AI.md](HUONG-DAN-CAI-DAT-CHO-AI.md).

## Dùng
| Trên Telegram | Tác dụng |
|---|---|
| Nhắn bất kỳ | Gửi yêu cầu cho Antigravity (nối tiếp cuộc trò chuyện) |
| Gửi **ảnh sản phẩm** kèm chú thích | Ghép sản phẩm lên người mẫu trên Google Flow, trả về ảnh 2K và bài đăng Facebook |
| `/format` | Hiện mẫu chú thích và bắt đầu khai báo một sản phẩm (trả lời ngay, không gọi Antigravity) |
| `/stop` | Dừng ngay việc đang chạy (ghép ảnh, trả lời...) và bỏ các việc đang xếp hàng |
| `/huy` | Hủy sản phẩm đang khai báo dở |
| `/new` | Bắt đầu cuộc trò chuyện mới |

## Ghép ảnh sản phẩm (Google Flow)

Gửi cho bot **một ảnh sản phẩm**, phần chú thích ghi:
```
mẫu: nu fix 1
số ảnh: 1
tên: Áo thun nam cổ tròn
link: https://s.shopee.vn/xxxx
```
Antigravity mở Google Flow trên Chrome của bạn, chọn ảnh người mẫu theo tên, ghép sản phẩm bằng công cụ **Vy Pipeline**, tải bản 2K. Mỗi ảnh mất khoảng 1–2 phút. Xong, bot gửi lại **bài đăng Facebook** và **các file ảnh 2K**. Cách làm chi tiết nằm trong skill `flow-ghep-anh`.

**Nhiều ảnh cho một sản phẩm** (công cụ tạo 1 ảnh mỗi lần chạy, bot sẽ chạy nhiều lần):
| Chú thích | Kết quả |
|---|---|
| `mẫu: nu fix 1` + `số ảnh: 3` | 3 ảnh, cùng mẫu `nu fix 1` |
| `mẫu: nu fix 1, nu fix 2, nam so mi` | 3 ảnh, mỗi mẫu 1 ảnh |
| `mẫu: nu fix 1, nu fix 2` + `số ảnh: 2` | 4 ảnh, mỗi mẫu 2 ảnh |

Tối đa **6 ảnh** mỗi lần gửi. Bài đăng Facebook vẫn chỉ có 1 bài.

**Bắt buộc đủ 4 dòng** `mẫu`, `số ảnh`, `tên`, `link` (ghi không dấu cũng được, link có thể dán trần). Nếu ảnh gửi lên còn thiếu hoặc sai (`số ảnh` không phải số, link không bắt đầu bằng `https://`, tổng quá 6 ảnh), bot **chưa làm** mà **giữ ảnh lại** và nhắc đúng những dòng còn thiếu. Bạn chỉ cần nhắn tiếp các dòng đó, không phải gửi lại ảnh; đủ là bot tự ghép. Cũng có thể gõ `/format` trước rồi gửi ảnh và từng dòng theo thứ tự tùy ý. Khi đang chờ, nhắn mỗi con số (vd `2`) được hiểu là số ảnh; nếu chỉ còn thiếu một dòng thì nhắn thẳng giá trị. Gõ `/huy` để bỏ ảnh đang chờ (ảnh chờ quá 30 phút cũng tự bỏ). Gõ `/format` để xem mẫu.

### Chuẩn bị (mỗi người làm một lần)
1. **Chrome**: chọn một profile Chrome, đăng nhập Google Flow (flow.google.com) trên profile đó.
2. **Extension [Playwright MCP Bridge](https://chromewebstore.google.com/detail/mmlmfjhmonkocbjadbfplnigmagldckm)**: cài vào **đúng profile đó**. Sau đó vào `chrome://extensions` → Playwright MCP Bridge → **Chi tiết**, bật **"Cho phép truy cập vào các URL của tệp"**. Thiếu bước này thì không tải được ảnh sản phẩm lên Flow. Bấm biểu tượng extension để lấy dòng `PLAYWRIGHT_MCP_EXTENSION_TOKEN=...`, `setup.ps1` sẽ hỏi.
3. **Công cụ Vy Pipeline**: xin chủ repo chia sẻ công cụ rồi tạo bản sao trong tài khoản Flow của bạn. Mở bản sao đó, chép link trên thanh địa chỉ (`https://flow.google.com/project/.../tool/...`) và điền vào `FLOW_TOOL_URL`. Ảnh tạo ra sẽ nằm trong thư viện của dự án chứa công cụ.
4. **Dự án ảnh người mẫu**: trên Flow, tạo dự án tên **`Dáng mẫu`** (tên khác thì điền vào `FLOW_MODELS_PROJECT`). Tải ảnh người mẫu lên rồi **đặt tên dễ nhớ** cho từng ảnh, ví dụ `nu fix 1`, `nam so mi`. Khi gửi ảnh sản phẩm, bạn ghi đúng tên này ở dòng `mẫu:`.
5. Chạy `setup.ps1`. Nếu đã cài bot rồi thì chạy lại vẫn được, cấu hình cũ được giữ nguyên.

### Khi bot đang ghép ảnh
- **Không cần mở Chrome trước**: chỉ cần bật máy và đăng nhập Windows. Khi có việc, Chrome tự mở đúng profile đã cài, làm xong thì tự tắt.
- Nếu chính bạn đang mở Chrome profile đó thì bot dùng luôn cửa sổ đang mở: đừng **thu nhỏ** cửa sổ trong lúc bot chạy (bị cửa sổ khác che thì không sao).
- Máy **ngủ (sleep)** thì bot dừng. Chưa thử trường hợp màn hình đang khóa (Win+L).
- Đừng để hai trợ lý AI cùng điều khiển Chrome một lúc.
- **Nhiều sản phẩm:** khi một sản phẩm đủ thông tin, bot bắt đầu ghép và hỏi "Làm thêm sản phẩm khác không?" (nút Có / Không, hoặc nhắn "có"/"không"). Chọn Có thì khai báo sản phẩm tiếp theo ngay trong lúc bot đang ghép; các sản phẩm được ghép lần lượt, xong cái nào gửi kết quả cái đó.
- Muốn dừng giữa chừng: gõ `/stop`. Bot tắt Antigravity (và Chrome do nó mở). Ảnh Flow đã tạo xong vẫn nằm trong thư viện Flow.
- Trong lúc bot đang làm, bạn vẫn nhắn được: lệnh và khai báo sản phẩm mới được trả lời ngay, còn việc cần Antigravity thì xếp hàng làm lần lượt.
- Không dùng bot để mở trang Shopee: Shopee chặn truy cập tự động bằng CAPTCHA.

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
