# CS2 update monitor (Steam + SteamDB) → Telegram

A small Python service that polls Counter‑Strike 2 updates from:

- Steam Store app 730 Atom news feed (primary)
- SteamDB app 730 patchnotes page (secondary fallback)

It deduplicates messages using a local `state.json` so restarts don’t resend the last update.

## Requirements

- Python 3.11+ recommended
- A Telegram bot token
- A target chat id (user, group, or channel)

## Setup

Create a virtualenv and install dependencies:

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate

pip install -r requirements.txt
```

Create your `.env`:

```bash
copy .env.example .env
```

Then edit `.env` and set:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`
- `CHECK_INTERVAL_SECONDS` (e.g. `60`)

## Getting a Telegram bot token

- Talk to `@BotFather` in Telegram
- Create a bot and copy the token it gives you

## Getting `TELEGRAM_CHAT_ID`

Common options:

- **Direct message**: send a message to your bot, then use a “getUpdates” call to see the chat id.
- **Group/channel**: add the bot, send a message, then check updates for the chat id.

Example (PowerShell):

```powershell
$token = "<YOUR_TOKEN>"
Invoke-RestMethod "https://api.telegram.org/bot$token/getUpdates"
```

## Run

```bash
python -m app.main
```

## Running as a background service

### Windows Task Scheduler (simple)

- Create a new task
- Trigger: “At startup” or “On a schedule”
- Action: start a program
  - Program/script: `python`
  - Add arguments: `-m app.main`
  - Start in: the project folder (so `.env` and `state.json` resolve)

### Linux systemd (sketch)

Create a unit that runs `python -m app.main` with `WorkingDirectory=` pointing to the project folder and `EnvironmentFile=` pointing to your `.env`.

## Notes

- Telegram messages use `parse_mode=HTML`, and dynamic fields are HTML-escaped.
- The monitor only updates `state.json` after a Telegram send succeeds.

