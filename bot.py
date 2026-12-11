"""MINE Telegram Bot: opt-in broadcasts, auto replies, and scheduled messages."""
from __future__ import annotations

import logging
import os
import re
from datetime import time
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ChatType
from telegram.ext import (
    Application, CommandHandler, ContextTypes, MessageHandler, filters,
)

from database import (
    add_subscriber, get_subscribers, is_subscribed, remove_subscriber,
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
AUTO_REPLY = os.getenv(
    "AUTO_REPLY_TEXT",
    "Thanks for your message! An admin will get back to you soon."
)
# Explicitly configured group/channel destinations only.
BROADCAST_CHAT_IDS = [
    value.strip() for value in os.getenv("BROADCAST_CHAT_IDS", "").split(",")
    if value.strip()
]

def admin(update: Update) -> bool:
    return bool(update.effective_user and update.effective_user.id in ADMIN_IDS)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = update.effective_chat
    user = update.effective_user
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
            "MINE Bot is active in this chat. Group replies depend on the "
            "configured auto-reply setting."
        )

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_user:
        remove_subscriber(update.effective_user.id)
    await update.effective_message.reply_text(
        "You have been unsubscribed. You will not receive bot broadcasts."
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = (
        "MINE Telegram Bot commands\n"
        "/start - subscribe (private chat)\n"
        "/stop - unsubscribe\n"
        "/help - show this help\n\n"
        "Admin commands:\n"
        "/broadcast your message - send to opted-in subscribers and "
        "configured destinations\n"
        "/schedule HH:MM your message - schedule a daily message (24-hour time)\n"
        "/cancel_schedule - cancel the daily scheduled message"
    )
    await update.effective_message.reply_text(message)

async def deliver_to_subscribers(context: ContextTypes.DEFAULT_TYPE, text: str) -> tuple[int, int]:
    sent = failed = 0
    # Sequential delivery and a small pause reduce rate-limit pressure.
    import asyncio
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
        await update.effective_message.reply_text(
            "Usage: /broadcast Your message"
        )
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
            "Usage: /schedule HH:MM Your daily message\n"
            "Example: /schedule 09:00 Good morning!"
        )
        return
    hour, minute = map(int, context.args[0].split(":"))
    message = " ".join(context.args[1:]).strip()
    for job in context.job_queue.get_jobs_by_name("mine-daily-broadcast"):
        job.schedule_removal()
    context.job_queue.run_daily(
        scheduled_message,
        time=time(hour=hour, minute=minute, tzinfo=TIMEZONE),
        data=message,
        name="mine-daily-broadcast",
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
        # Only reply to people who have explicitly started the bot.
        if is_subscribed(chat.id):
            await update.effective_message.reply_text(AUTO_REPLY)
    elif chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
        await update.effective_message.reply_text(AUTO_REPLY)

async def post_init(application: Application) -> None:
    await application.bot.set_my_commands([
        ("start", "Subscribe / activate the bot"),
        ("stop", "Unsubscribe from broadcasts"),
        ("help", "Show available commands"),
    ])

def main() -> None:
    if not TOKEN:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN in your .env file.")
    if not ADMIN_IDS:
        raise RuntimeError("Set at least one ADMIN_USER_IDS value in .env.")
    app = Application.builder().token(TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("broadcast", broadcast))
    app.add_handler(CommandHandler("schedule", schedule))
    app.add_handler(CommandHandler("cancel_schedule", cancel_schedule))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, auto_reply))
    log.info("MINE Telegram Bot is running.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
