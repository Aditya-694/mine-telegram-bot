"""MINE Telegram Bot: opt-in broadcasts, auto replies, and scheduled messages."""
from __future__ import annotations

import logging
import os
import re
from datetime import datetime, time
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from telegram import BotCommand, Update
from telegram.constants import ChatType
from telegram.ext import (
    Application, CommandHandler, ContextTypes, MessageHandler, filters,
)

from database import (
    add_subscriber, get_subscribers, get_setting, is_subscribed,
    remove_subscriber, set_setting, subscriber_count,
)

load_dotenv()
logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
)
log = logging.getLogger("mine-bot")

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
ADMIN_IDS = {
    int(value) for value in os.getenv("ADMIN_USER_IDS", "").split(",")
    if value.strip().isdigit()
}
TIMEZONE = ZoneInfo(os.getenv("TIMEZONE", "Asia/Kolkata"))
DEFAULT_AUTO_REPLY = os.getenv(
    "AUTO_REPLY_TEXT",
    "Thanks for your message! An admin will get back to you soon."
)
BROADCAST_CHAT_IDS = [
    value.strip() for value in os.getenv("BROADCAST_CHAT_IDS", "").split(",")
    if value.strip()
]

def admin(update: Update) -> bool:
    return bool(update.effective_user and update.effective_user.id in ADMIN_IDS)

def current_auto_reply() -> str:
    return get_setting("auto_reply", DEFAULT_AUTO_REPLY)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat, user = update.effective_chat, update.effective_user
    if not chat or not user:
        return
    if chat.type == ChatType.PRIVATE:
        add_subscriber(user.id, user.first_name or "Telegram user")
        await update.effective_message.reply_text(
            "Welcome to MINE Bot! You are subscribed to messages.\n"
            "Use /stop any time to unsubscribe and /help to see commands."
        )
    else:
        await update.effective_message.reply_text(
            "MINE Bot is active in this chat. Use /help to see commands."
        )

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user:
        remove_subscriber(update.effective_user.id)
    await update.effective_message.reply_text(
        "You have been unsubscribed from private bot broadcasts."
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    public = (
        "MINE Telegram Bot commands\n"
        "/start - subscribe / activate\n"
        "/stop - unsubscribe\n"
        "/help - show commands\n"
        "/about - bot information\n"
        "/id - show your user and chat ID\n"
        "/time - current configured time\n"
        "/ping - check bot response"
    )
    if admin(update):
        public += (
            "\n\nAdmin commands:\n"
            "/admin - admin command guide\n"
            "/stats or /users - subscriber statistics\n"
            "/setreply Your text - change auto-reply\n"
            "/broadcast Your message - broadcast to opted-in users/configured chats\n"
            "/schedule HH:MM Your message - set daily message\n"
            "/cancel_schedule or /clear - cancel daily message"
        )
    await update.effective_message.reply_text(public)

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "MINE Telegram Bot\nFeatures: automatic replies, daily scheduled messages, "
        "and admin-managed broadcasts. Private broadcasts are only sent to users "
        "who subscribed with /start. Use /stop to unsubscribe."
    )

async def show_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    chat = update.effective_chat
    if user and chat:
        await update.effective_message.reply_text(
            f"Your Telegram user ID: {user.id}\nThis chat ID: {chat.id}"
        )

async def show_time(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    now = datetime.now(TIMEZONE)
    await update.effective_message.reply_text(
        f"Current time: {now.strftime('%d-%m-%Y %I:%M:%S %p')} ({TIMEZONE})"
    )

async def ping(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text("Pong! MINE Bot is online.")

async def admin_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not admin(update):
        await update.effective_message.reply_text("Admin-only command.")
        return
    await update.effective_message.reply_text(
        "MINE Admin Panel\n"
        "/stats - total opted-in subscribers\n"
        "/users - same subscriber count\n"
        "/setreply Your text - update auto-reply\n"
        "/broadcast Your message - send permitted broadcast\n"
        "/schedule HH:MM Your message - daily schedule\n"
        "/cancel_schedule or /clear - cancel schedule"
    )

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not admin(update):
        await update.effective_message.reply_text("Admin-only command.")
        return
    await update.effective_message.reply_text(
        f"Subscriber statistics\nOpted-in private users: {subscriber_count()}\n"
        f"Configured group/channel destinations: {len(BROADCAST_CHAT_IDS)}"
    )

async def set_reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not admin(update):
        await update.effective_message.reply_text("Admin-only command.")
        return
    message = " ".join(context.args).strip()
    if not message:
        await update.effective_message.reply_text("Usage: /setreply Your new auto-reply")
        return
    if len(message) > 1500:
        await update.effective_message.reply_text("Auto-reply must be 1500 characters or fewer.")
        return
    set_setting("auto_reply", message)
    await update.effective_message.reply_text("Auto-reply updated successfully.")

async def deliver_to_subscribers(context: ContextTypes.DEFAULT_TYPE, text: str) -> tuple[int, int]:
    import asyncio
    sent = failed = 0
    for chat_id in get_subscribers():
        try:
            await context.bot.send_message(chat_id=chat_id, text=text)
            sent += 1
            await asyncio.sleep(0.05)
        except Exception as exc:
            failed += 1
            log.warning("Could not message subscriber %s: %s", chat_id, exc)
    return sent, failed

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not admin(update):
        await update.effective_message.reply_text("Admin-only command.")
        return
    message = " ".join(context.args).strip()
    if not message:
        await update.effective_message.reply_text("Usage: /broadcast Your message")
        return
    sent, failed = await deliver_to_subscribers(context, message)
    destination_sent = destination_failed = 0
    for chat_id in BROADCAST_CHAT_IDS:
        try:
            await context.bot.send_message(chat_id=chat_id, text=message)
            destination_sent += 1
        except Exception as exc:
            destination_failed += 1
            log.warning("Configured destination %s failed: %s", chat_id, exc)
    await update.effective_message.reply_text(
        f"Broadcast finished. Subscribers: {sent} sent, {failed} failed. "
        f"Configured chats: {destination_sent} sent, {destination_failed} failed."
    )

async def scheduled_message(context: ContextTypes.DEFAULT_TYPE) -> None:
    message = context.job.data
    sent, failed = await deliver_to_subscribers(context, message)
    for chat_id in BROADCAST_CHAT_IDS:
        try:
            await context.bot.send_message(chat_id=chat_id, text=message)
        except Exception as exc:
            log.warning("Scheduled delivery to %s failed: %s", chat_id, exc)
    log.info("Scheduled message delivered to %s subscribers (%s failed)", sent, failed)

async def schedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not admin(update):
        await update.effective_message.reply_text("Admin-only command.")
        return
    if len(context.args) < 2 or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", context.args[0]):
        await update.effective_message.reply_text(
            "Usage: /schedule HH:MM Your daily message\nExample: /schedule 09:00 Good morning!"
        )
        return
    hour, minute = map(int, context.args[0].split(":"))
    message = " ".join(context.args[1:]).strip()
    for job in context.job_queue.get_jobs_by_name("mine-daily-broadcast"):
        job.schedule_removal()
    context.job_queue.run_daily(
        scheduled_message, time=time(hour=hour, minute=minute, tzinfo=TIMEZONE),
        data=message, name="mine-daily-broadcast",
    )
    await update.effective_message.reply_text(
        f"Daily message scheduled for {hour:02d}:{minute:02d} ({TIMEZONE})."
    )

async def cancel_schedule(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not admin(update):
        await update.effective_message.reply_text("Admin-only command.")
        return
    jobs = context.job_queue.get_jobs_by_name("mine-daily-broadcast")
    for job in jobs:
        job.schedule_removal()
    await update.effective_message.reply_text(
        "Daily schedule cancelled." if jobs else "There is no active daily schedule."
    )

async def auto_reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    if not chat or not update.effective_message or not update.effective_message.text:
        return
    if chat.type == ChatType.PRIVATE:
        if is_subscribed(chat.id):
            await update.effective_message.reply_text(current_auto_reply())
    elif chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
        await update.effective_message.reply_text(current_auto_reply())

async def post_init(application: Application) -> None:
    commands = [
        BotCommand("start", "Subscribe / activate"),
        BotCommand("stop", "Unsubscribe"),
        BotCommand("help", "Show commands"),
        BotCommand("about", "About MINE Bot"),
        BotCommand("id", "Show user and chat ID"),
        BotCommand("time", "Show current time"),
        BotCommand("ping", "Check bot status"),
        BotCommand("admin", "Admin command guide"),
        BotCommand("stats", "Subscriber statistics (admin)"),
        BotCommand("users", "Subscriber count (admin)"),
        BotCommand("setreply", "Change auto-reply (admin)"),
        BotCommand("broadcast", "Send opted-in broadcast (admin)"),
        BotCommand("schedule", "Schedule daily message (admin)"),
        BotCommand("cancel_schedule", "Cancel daily message (admin)"),
        BotCommand("clear", "Cancel daily message (admin)"),
    ]
    await application.bot.set_my_commands(commands)

def main() -> None:
    if not TOKEN:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN in your .env file.")
    if not ADMIN_IDS:
        raise RuntimeError("Set at least one ADMIN_USER_IDS value in .env.")
    app = Application.builder().token(TOKEN).post_init(post_init).build()
    handlers = [
        ("start", start), ("stop", stop), ("help", help_command),
        ("about", about), ("id", show_id), ("time", show_time),
        ("ping", ping), ("admin", admin_help), ("stats", stats),
        ("users", stats), ("setreply", set_reply), ("broadcast", broadcast),
        ("schedule", schedule), ("cancel_schedule", cancel_schedule),
        ("clear", cancel_schedule),
    ]
    for command, callback in handlers:
        app.add_handler(CommandHandler(command, callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, auto_reply))
    log.info("MINE Telegram Bot is running.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
