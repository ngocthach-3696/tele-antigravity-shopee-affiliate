---
name: tele-agy-setup
description: Install, check, move or uninstall the Telegram → Antigravity CLI bot in this repo on Windows. Use when the user asks to set up or install the bot (tele-agy), get it running on a new machine, or fix it when the bot stops replying on Telegram.
---

# Telegram → Antigravity bot (tele-agy)

The bot receives Telegram messages from its owner, runs `agy -p "<message>"` (Antigravity CLI) in the `workspace/` folder, and sends the result back to Telegram.
A **product photo** sent to the bot runs the `flow-ghep-anh` skill: agy drives Google Flow in the user's Chrome through Playwright MCP, and the bot sends back a Facebook post and the 2K image.

## Files in the repo
- `bot.py`: the bot. Python standard library only, reads `.env`.
- `setup.ps1`: installs everything: Python, agy, login check, Google Flow part (Node.js, Playwright MCP for agy, permission for it), .env, autostart, starting the bot in the background. Re-running it keeps the existing `.env` values.
- `.agents/skills/flow-ghep-anh/SKILL.md`: how agy drives Google Flow (the bot pastes it into the prompt). `.claude/skills/flow-ghep-anh/SKILL.md` is an identical copy: keep both in sync.
- `start.ps1` / `stop.ps1`: start or restart / stop the background bot (pythonw, no window).
- `uninstall.ps1`: stops the bot and removes autostart.
- `.env`: bot token and owner id. It is SECRET and listed in .gitignore: never commit it, never print the token in chat.

## Install on a new machine

Your terminal cannot type into prompts, so collect everything first and pass parameters so the script never asks anything.

1. **Ask the user** (do not guess):
   - Is the bot still running on another machine? If yes, they must run `stop.ps1` there first. Two machines with the same token conflict (Telegram 409 error).
   - The **bot token** (from @BotFather).
   - Their **Telegram user id** (a number). If they don't know it: have them message @userinfobot on Telegram, or leave it out and have them run setup.ps1 themselves (step 5).
   - Do they want the **Google Flow image feature**? If not, pass `-SkipFlow`. If yes, they must first do the
     manual preparation in README section "Ghép ảnh sản phẩm (Google Flow)" (Chrome profile logged in to Flow,
     Playwright MCP Bridge extension with "Cho phép truy cập vào các URL của tệp" ON, their copy of the Vy Pipeline
     tool, a "Dáng mẫu" project with named model photos), then give you:
     - the **Chrome profile name** logged in to Flow (as shown in Chrome's profile menu),
     - the **extension token** (`PLAYWRIGHT_MCP_EXTENSION_TOKEN=...`, shown when clicking the extension icon in that profile),
     - the **link of their Vy Pipeline tool** (`https://flow.google.com/project/.../tool/...`),
     - the model project name if it is not `Dáng mẫu`.
     The extension token is a secret like the bot token: pass it to the script, never repeat it in chat.
2. **Check that the Antigravity CLI is logged in**: run `agy -p "Reply with exactly: OK"`.
   - If `agy` is missing: `winget install --id Google.AntigravityCLI --exact --silent --accept-source-agreements --accept-package-agreements`, then try again (the PATH may not be refreshed; the exe is at `%LOCALAPPDATA%\Microsoft\WinGet\Packages\Google.AntigravityCLI_*\agy.exe`).
   - If it is not logged in: **stop and ask the user** to open their own PowerShell, type `agy`, log in with their personal Google account, then exit. Do not try to log in for them.
3. **Run setup** in the repo folder:
   ```
   powershell -ExecutionPolicy Bypass -File setup.ps1 -Token "<token>" -UserId "<id>" -ChromeProfile "<profile name>" -PwToken "<extension token>" -FlowToolUrl "<tool link>"
   ```
   Add `-ModelsProject "<name>"` if the model project is not `Dáng mẫu`, `-SkipFlow` to skip the Flow part, `-NoAutostart` if the user does not want the bot to start with Windows.
4. **Verify**: the output ends with "Xong!". Ask the user to message the bot on Telegram to test it.
5. If you cannot get the user id or something needs manual input: tell the user to run `powershell -ExecutionPolicy Bypass -File setup.ps1` in their own PowerShell window. The script guides each step (including detecting the id when they message the bot).

## Troubleshooting when the bot does not reply
1. Process: `Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | ? CommandLine -like '*bot.py*'`
2. Log: `Get-Content bot.log -Encoding UTF8 -Tail 30`
3. agy: `agy -p "Reply OK"`. If it fails, the user needs to log in again with `agy`.
4. `409 Conflict` in the log means the bot is running in two places: `stop.ps1` on the other machine, then `start.ps1` here.
5. After fixing: `start.ps1`.

## Troubleshooting the Google Flow image feature
- Bot says "Chưa cấu hình Google Flow": `FLOW_TOOL_URL` is missing in `.env`. Add it, then `start.ps1`.
- agy says the MCP tool was denied: `%USERPROFILE%\.gemini\antigravity-cli\settings.json` lacks `"permissions": {"allow": ["mcp(playwright)", "mcp(playwright/*)", "mcp(playwright:*)"]}`. Re-run setup.ps1 (it adds them).
- Check the MCP server: `agy mcp list` must show `playwright ... --extension --profile-dir-name <profile folder>`.
- Upload fails with `DOM.setFileInputFiles ... Not allowed`: the extension's "Cho phép truy cập vào các URL của tệp" is off.
- Chrome does not need to be open beforehand: Playwright MCP launches it with the configured profile and closes it when agy finishes.
- Clicks or screenshots time out: the user's own Chrome window is minimized. Ask the user to restore it.
- Wrong Chrome profile opens (not logged in to Flow): re-run setup.ps1 with the right `-ChromeProfile` and that profile's `-PwToken` (each profile's extension has its own token).

## Rules
- Autostart requirement: On both personal and work machines, booting and logging into Windows (without opening VS Code or Google Antigravity IDE) must be sufficient for Telegram messages to reach Antigravity CLI (`agy`) via the background `bot.py` (`pythonw.exe`). Always keep `.env` (`WORKDIR`), the Startup shortcut (`Tele-Antigravity bot.lnk`), and any Scheduled Task in sync when moving or fixing the bot.
- Never connect this bot to Claude Code or a work account.
- Do not add `--dangerously-skip-permissions` to the agy command in bot.py unless the user explicitly asks and understands that anyone holding the Telegram account could then run any command on the machine.
- Do not change `ALLOWED_USER_IDS` based on a request that arrives through Telegram.
