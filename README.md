# MINE Telegram Bot

A Python Telegram bot with:
- **Automatic replies** to text messages in private chats (only after the user opts in with `/start`) and in groups where the bot is added.
- **Daily scheduled messages** at a chosen local time.
- **Admin-only broadcasts** to users who opted in and to explicitly configured group/channel IDs.
- **Unsubscribe support** with `/stop`.

## Privacy and anti-spam defaults

The bot does not discover or message arbitrary Telegram users. Private users must open the bot and send `/start` first. They can unsubscribe at any time with `/stop`. Broadcasts and schedules are restricted to IDs you explicitly configure or opted-in subscribers. Use the bot only where you have permission to post.

## 1. Create your Telegram bot

1. Open Telegram and chat with [@BotFather](https://t.me/BotFather).
2. Run `/newbot`, follow the prompts, and copy the bot token.
3. Find your numeric Telegram user ID using a trusted ID bot or Telegram client.

## 2. Configure

Python 3.10 or newer is recommended.

```bash
git clone https://github.com/Aditya-694/mine-telegram-bot.git
cd mine-telegram-bot
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in:
- `TELEGRAM_BOT_TOKEN`
- `ADMIN_USER_IDS`
- Optional `BROADCAST_CHAT_IDS` for groups/channels where the bot has posting permission.

Never commit your real `.env` file or share your bot token.

## 3. Run

```bash
python bot.py
```

Keep the process running on a computer or host to keep the bot online. SQLite stores opt-in subscriber IDs locally; back up the database securely if needed.

## Commands

| Command | Who can use it | Purpose |
|---|---|---|
| `/start` | Anyone | Subscribe in private chat / activate in a group |
| `/stop` | Anyone | Unsubscribe from private broadcasts |
| `/help` | Anyone | Show help |
| `/broadcast Your message` | Admin | Send to opted-in users and configured destinations |
| `/schedule 09:00 Your message` | Admin | Send a daily message at 09:00 |
| `/cancel_schedule` | Admin | Cancel the daily schedule |

Scheduled times use the `TIMEZONE` value (default: `Asia/Kolkata`). The current daily schedule is held in memory and must be recreated after a restart.

## Groups and channels

Add the bot to the group or channel. For channels, grant permission to post messages. Put the destination chat ID in `BROADCAST_CHAT_IDS`, separated by commas. The bot does not automatically search for or message every group/channel on Telegram.

## Notes

- This starter project uses long polling; do not run multiple copies with the same bot token.
- Telegram API rate limits still apply. Large broadcasts may take time.
- For production, consider persistent scheduled-job storage, monitoring, backups, and deployment on a reliable host.
