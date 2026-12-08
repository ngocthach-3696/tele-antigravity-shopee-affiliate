---
name: flow-ghep-anh
description: Make a Shopee affiliate post from a product photo. Put the product on a chosen model with the "Vy Pipeline" tool in Google Flow (Playwright MCP driving the user's Chrome), download the result in 2K, and write a Vietnamese Facebook post with the affiliate link. Use when the user sends a product photo with a model name (mẫu), product name and/or Shopee link, or asks to "ghép ảnh", "ghép mẫu", "tạo ảnh sản phẩm", "làm bài đăng".
---

# Ghép ảnh sản phẩm lên người mẫu trên Google Flow và viết bài đăng

Reply to the user in Vietnamese. The user does Shopee affiliate marketing: they pick a product on Shopee,
send its photo, and want back (1) a 2K photo of a model wearing/holding the product, made in Google Flow,
and (2) a ready-to-post Facebook text with their affiliate link.

## Input

- **Product photo**: a local file path given in the request (the Telegram bot saves it under `workspace/inbox/`).
- **Request text**, usually like:
  ```
  mẫu: nu fix 1
  số ảnh: 3
  tên: Áo thun nam cổ tròn
  link: https://s.shopee.vn/xxxx
  ```
  **All four lines are required** (mẫu, số ảnh, tên, link). The Telegram bot already refuses photos whose
  caption misses one; if a request still lacks one, stop before generating and ask for it. Do not guess.

**Number of images**: the tool makes 1 image per run, so make several images by running it several times.
- `mẫu:` with one name and `số ảnh: N` → N images with that model.
- `mẫu:` with several names separated by commas → 1 image per model, in the order given. If `số ảnh: N` is
  also given, make N images per model.
- Maximum **6 images** per request. If more is asked, stop and ask the user to lower it.
Build the job list first, e.g. `[nu fix 1, nu fix 1, nu fix 2]`, check every model name exists (step 3), then
generate.

**Model (mẫu)**: the name of one image in the user's Flow model project (`FLOW_MODELS_PROJECT`, see
Configuration). Each user names their own model images, e.g. `nu fix 1`, `nu ao dai 2`, `nam so mi`. The real list
is what the media picker shows for that project (step 3); read it there, do not assume names.

The user decides the model. If they wrote a name, pick the picker option that matches it (ignore case, accents
and extra spaces). If they only wrote "nữ"/"nam" or no model: if exactly one name in the list fits, use it;
otherwise **stop before generating and ask which model**, listing the names from the picker. Do not guess.

If the product photo, name or link is missing, stop and ask for it before generating.

## Prerequisites (tell the user if one is missing; do not try to work around it)

- Playwright MCP in extension mode (`--extension --profile-dir-name "<Chrome profile folder>"`), connected to
  the Chrome profile that is logged in to Google Flow. Setup: `setup.ps1` in the repo (see README).
- In that profile, extension **Playwright MCP Bridge** has **"Cho phép truy cập vào các URL của tệp"** ON.
  Without it, uploading the product photo fails with `DOM.setFileInputFiles ... Not allowed`.
- Chrome does not need to be open: Playwright MCP launches it with that profile when needed and closes it
  afterwards. If the user has that Chrome profile open themselves, it is reused.
- The Chrome window is **not minimized** and the controlled tab is visible. If clicks/screenshots time out
  ("waiting for element to be visible", screenshot timeout), the window is minimized or another tab is in front:
  tell the user to bring Chrome/the Flow tab to the front, then continue.
- Logged in to Google Flow in that profile.

## Configuration

Values come from the repo's `.env` file. The Telegram bot pastes them into the request under "Cấu hình".
If you run this skill directly (not via the bot), read only these `FLOW_` lines from `.env` (never print the
other lines, they hold the bot token).

- `FLOW_TOOL_URL`: the user's copy of the "Vy Pipeline" tool,
  `https://flow.google.com/project/<project id>/tool/<tool id>`. If it is missing, stop and tell the user to
  open their copy of Vy Pipeline in Flow, copy the address bar, and put it in `.env` as `FLOW_TOOL_URL=...`.
- **Library URL** = `FLOW_TOOL_URL` without the `/tool/<tool id>` part: the project's media library, where
  generated images land, newest first.
- `FLOW_MODELS_PROJECT`: name of the Flow project holding the model photos (default `Dáng mẫu`).
- Downloads folder: `%USERPROFILE%\Downloads` unless `DOWNLOADS_DIR` is set (2K files are named
  `<title>_<first 8 chars of image id>_2K.png`).

## How to drive the page

- The tool runs inside an **iframe**. Its controls appear in `browser_snapshot` with refs like `f12e162`.
  Refs change after every reload: always take a fresh snapshot before clicking. Right after the page loads the
  iframe may be empty in the snapshot: wait until text `Chạy Pipeline` is visible, wait ~3 s more, snapshot again.
- Snapshots are long. Save them to a file (`filename`) and search the file for the names below instead of
  reading everything.
- Click by ref from the snapshot. Buttons are found by these exact accessible names.
- **Never press Escape to close the media picker.** When the picker closes without a choice, the tool opens a
  Windows file chooser by itself and every later action fails with "does not handle the modal state".
  If that happens, call `browser_file_upload` with no paths to cancel it.

## Steps

### 1. Open the tool
Navigate to `FLOW_TOOL_URL`. Wait for `Chạy Pipeline`, then snapshot. In the snapshot:
- node A: `button "Media Gallery"` (first one), followed by a label with the current model name;
- node B: `button "Media Gallery"` (second one), followed by the current product file name;
- `button "Chạy Pipeline (Tạo Ảnh)"`;
- result: `img "Shopee Look AI"`, `button "Tạo lại (x1)"`, `button "Tải"`.

### 2. Remember the current result image id
If `img "Shopee Look AI"` exists, run `browser_evaluate` on it with `(img) => img.currentSrc` and keep the id
(the part after `/image/` and before `?`). The new image must have a different id.

### 3. Set model A (skip if the label under node A already equals the requested name)
1. Click node A's `Media Gallery` (the first one). A dialog `Chọn nội dung nghe nhìn` opens.
2. Click `combobox "Chọn dự án"`, then `option "<FLOW_MODELS_PROJECT>"`. Snapshot and read the model names (the `option` items).
   The first time, check that every model in the job list is there. If one is missing, choose any model now
   (to close the dialog safely), then stop and ask the user, listing the names.
3. Snapshot; click `option "<model name>"`; click `button "Thêm nội dung nghe nhìn"`.
4. Snapshot: the label under node A must now be the model name.

### 4. Set product B (once per request)
1. Click node B's `Media Gallery` (the second one).
2. In the dialog click `button "Tải nội dung nghe nhìn lên"`. A file chooser opens.
3. `browser_file_upload` with the absolute path of the product photo.
4. Wait ~4 s, snapshot. The uploaded file is first in the list as `option "<file name>"`. Click it,
   then `button "Thêm nội dung nghe nhìn"`.
5. Snapshot: the label under node B must be the uploaded file name.
Use a file name unique to this job (the bot already names files by time), so you never pick an older upload.

### 5. Generate (repeat for each item of the job list)
For each item, in order:
1. If its model differs from the model now in node A, do step 3 for it.
2. Click `button "Chạy Pipeline (Tạo Ảnh)"` (take a fresh snapshot first). The status bar shows
   `Đang kích hoạt tạo Ảnh AI…`.
3. Wait 20 s, then check `img "Shopee Look AI"` src every 10 s until its id differs from the previous id
   (step 2 for the first image, the last new id after that). Max ~3 min.
4. Record the new id and the full src URL. Keep a list of them in generation order.
If an error message appears or nothing changes, take a screenshot. If at least one image was made, continue
with what you have and mention it; otherwise report it and stop.

Look at each result (screenshot). If the product is clearly wrong (wrong garment or colour), regenerate that
item once (click `Chạy Pipeline (Tạo Ảnh)` again); the wrong image is then simply not reported. Never more
than one retry per item.

### 6. Download 2K (once, after all images are made)
Do not use the tool's `Tải` button: when clicked by automation it saves nothing.
The library shows newest first, so the images of this request are the first tiles. Let K = number of
generations you ran in step 5, retries included (the last K tiles made).
For i = 1..K:
1. Navigate to the library URL (see Configuration). Wait ~4 s, snapshot.
2. Click the i-th `img "Ô hiển thị hình ảnh của người dùng"`. The URL becomes `.../edit/<id>`.
3. Click `button "Tải nội dung nghe nhìn xuống"`, then `menuitem "2K Đã tăng độ phân giải"`.
4. Flow upscales for ~10 s, then saves the file in Downloads as `<title>_<first 8 chars of the image id>_2K.png`.
Skip tiles that were wrong results you retried if you can tell them apart; downloading an extra one is
harmless, because the bot only sends files whose id you report.
You do not need to find the files yourself: report the ids (step 8) and the Telegram bot picks the files up.
If you can run shell commands and are not running under the bot, you may check them.
If the download menu fails, say so; the bot then falls back to the preview image (768×1376, not 2K).

### 7. Write the Facebook post
Vietnamese, friendly, short, for a personal page or group:
- a catchy first line about the product, 2–4 short lines on looks/material/how to wear it (only what the photo
  and the product name show: do not invent prices, discounts, sizes or materials),
- a call to action with the affiliate link exactly as given,
- 3–5 hashtags.
Keep it under ~600 characters. Do not add emoji spam (2–4 emoji at most).

### 8. Answer
When everything worked, the answer is ONLY the Facebook post text, ready to copy: no report, no steps, no
heading, no "Đây là bài đăng…", no notes. One post per request, however many images. Then these machine
lines at the very end, each alone on its line, one pair per good image, in generation order, so the Telegram
bot can fetch and send the images (the bot hides them from the user):
```
IMAGE_ID: 60ea946a-9cc6-4b03-865b-e47ae1e37125
IMAGE_URL: https://flow-content.google/image/60ea946a-...?Expires=...&KeyName=...&Signature=...
IMAGE_ID: 7b21c0de-...
IMAGE_URL: https://flow-content.google/image/7b21c0de-...
```
- `IMAGE_ID`: a new image id from step 5 (not the wrong results you retried).
- `IMAGE_URL`: its full src URL from step 5 (fallback if the 2K file is missing).
- If you already have the local 2K file path, you may add `FILE: <absolute path>`.
Only when something went wrong (a step failed, the product looked wrong, no 2K file, a missing name or link),
add ONE short line after the post saying what. If image generation failed, write no machine lines and say in
1–2 lines which step failed and why.

## Do not
- Do not touch other projects, delete media, or change the tool's prompt/settings unless asked.
- Do not use the "Chỉnh sửa" (edit tool) tab or the tool's chat box.
- Do not open Shopee pages: Shopee blocks automated visits with a CAPTCHA.
