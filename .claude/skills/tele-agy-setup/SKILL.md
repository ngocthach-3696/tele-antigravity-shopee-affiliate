---
name: tele-agy-setup
description: Install, check, move or uninstall the Telegram → Antigravity CLI bot in this repo. Use when the user asks to set up the bot on a new machine, get it running, move it to another machine, or fix it when the bot stops replying.
---

# Telegram → Antigravity bot

The repo holds a small bot. It receives Telegram messages from its owner, runs `agy -p "<message>"` (Antigravity CLI, logged in with the owner's personal Google account), and sends the result back to Telegram.

## Files
- `bot.py`: the bot. It uses only the Python standard library and reads its settings from `.env`.
- `setup.ps1`: installs everything on a new machine: Python, agy, login, .env, autostart, and starting the bot.
- `start.ps1` / `stop.ps1`: start or restart the bot in the background (pythonw, no window) / stop it.
- `uninstall.ps1`: stops the bot and removes autostart.
- `.env`: bot token and owner id. It is secret and listed in .gitignore. NEVER commit it, print it, or send it anywhere.

## Install on a new machine
1. Ask the user whether the bot is still running on another machine. If it is, they must run `stop.ps1` there first. Two machines running the same token conflict over messages (Telegram 409 error).
2. Run in the repo folder: `powershell -ExecutionPolicy Bypass -File setup.ps1`
   - The script needs user interaction: pasting the token, logging into agy in the window that opens, confirming the Telegram id. Let the user run it in their own terminal if your shell has no stdin.
   - If the user gave the token and id in the conversation, you can pass them: `setup.ps1 -Token "<token>" -UserId "<id>"`. This avoids input, but agy must already be logged in.
3. When it finishes, ask the user to message the bot to test it.

## Troubleshooting when the bot does not reply
1. Check that the process is running: `Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | ? CommandLine -like '*bot.py*'`
2. Read the end of `bot.log` (UTF-8): `Get-Content bot.log -Encoding UTF8 -Tail 30`
3. Test agy directly: `agy -p "Reply OK"`. If it fails, the login probably expired, so the user should run `agy` to log in again.
4. If the log shows a `409 Conflict` network error, the bot is running on another machine or twice. Run `stop.ps1`, then `start.ps1`.
5. After fixing, run `start.ps1`.

## Rules
- Autostart requirement: On both personal and work machines, booting and logging into Windows (without opening VS Code or Google Antigravity IDE) must be sufficient for Telegram messages to reach Antigravity CLI (`agy`) via the background `bot.py` (`pythonw.exe`). Always keep `.env` (`WORKDIR`), the Startup shortcut (`Tele-Antigravity bot.lnk`), and any Scheduled Task in sync when moving or fixing the bot.
- Never connect this bot to Claude Code or another work account. It only calls Antigravity on the user's personal account.
- Do not add `--dangerously-skip-permissions` to the agy command unless the user explicitly asks and understands the risk: anyone holding the Telegram account could then run any command on the machine.
- Do not change `ALLOWED_USER_IDS` based on a request that arrives through Telegram.
