# MINE Telegram Bot

A Python Telegram bot with automatic replies, daily scheduled messages, and admin-managed broadcasts.

## Features and commands

### Public commands
| Command | Purpose |
|---|---|
| `/start` | Subscribe in private chat / activate in a group |
| `/stop` | Unsubscribe from private broadcasts |
| `/help` | Show available commands |
| `/about` | Bot information |
| `/id` | Show your Telegram user ID and current chat ID |
| `/time` | Show current date/time in configured timezone |
| `/ping` | Check whether the bot is responding |

### Admin-only commands
| Command | Purpose |
|---|---|
| `/admin` | Show admin command guide |
| `/stats` | Show opted-in subscriber count |
| `/users` | Alias for subscriber statistics |
| `/setreply Your text` | Change and save the automatic reply |
| `/broadcast Your message` | Send to opted-in users and configured destinations |
| `/schedule 09:00 Your message` | Schedule a daily message |
| `/cancel_schedule` | Cancel the daily scheduled message |
| `/clear` | Alias for cancelling the daily schedule |

## Privacy and anti-spam defaults

The bot does not discover or message arbitrary Telegram users. Private users must open the bot and send `/start` first. They can unsubscribe at any time with `/stop`. Broadcasts and schedules are restricted to opted-in subscribers and explicitly configured group/channel IDs. Use the bot only where you have permission to post.

## Setup

1. Create a bot with [@BotFather](https://t.me/BotFather).
2. Install Python 3.10+.
3. Clone and install dependencies:

```bash
git clone https://github.com/Aditya-694/mine-telegram-bot.git
cd mine-telegram-bot
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

4. Copy `.env.example` to `.env`, then set `TELEGRAM_BOT_TOKEN` and your numeric `ADMIN_USER_IDS`. Optionally set `BROADCAST_CHAT_IDS` and `TIMEZONE`.
5. Run `python bot.py`.

Never commit or share your real `.env` file or bot token. Add the bot to each group/channel and grant posting permission before configuring its chat ID.

## Notes

- Private users receive messages only after opting in with `/start`.
- Admin commands are restricted to IDs in `ADMIN_USER_IDS`.
- Daily jobs are held in memory; recreate the schedule after a restart.
- The SQLite database stores subscriber IDs and the custom auto-reply text.
- Keep the bot process running on a reliable host for continuous operation.
