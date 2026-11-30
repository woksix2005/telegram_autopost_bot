import asyncio
import logging
import os, threading, time
import sys
import telebot

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from flask import Flask

from config import BOT_TOKEN
from database import init_db
from handlers import router
from scheduler_service import scheduler, start_scheduler


TOKEN = os.environ.get("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)


async def health(_request: web.Request) -> web.Response:
    logging.debug("Health check received for %s", _request.path)
    return web.Response(text="Bot ishlayapti", status=200)


async def start_health_server() -> web.AppRunner:
    app = web.Application()
    app.router.add_get("/", health)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(
        runner,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "10000")),
    )
    try:
        await site.start()
    except Exception:
        await runner.cleanup()
        raise

    return runner


async def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN muhit o'zgaruvchisi sozlanmagan.")

    init_db()
    logging.info("Baza ishga tushirildi.")

    async with Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    ) as bot:
        dp = Dispatcher()
        dp.include_router(router)

        start_scheduler(bot)
        runner = await start_health_server()
        logging.info("Scheduler va HTTP health server ishga tushdi.")

        try:
            await bot.delete_webhook(drop_pending_updates=True)
            logging.info("Bot ishga tushdi. Xabarlar kutilmoqda...")
            await dp.start_polling(bot)
        finally:
            await runner.cleanup()
            if scheduler.running:
                scheduler.shutdown(wait=False)


# @bot.message_handler(commands=["start", "help"])
# def send_welcome(message):
#     bot.reply_to(message, "Howdy, how are you doing?")


# @bot.message_handler(func=lambda message: True)
# def echo_all(message):
#     bot.reply_to(message, message.text)


app = Flask(__name__)


@app.route("/")
def health():
    return "Bot ishlayapti", 200


def run_bot():
    bot.remove_webhook()
    while True:  # xato bo'lsa qayta urinadi
        try:
            bot.infinity_polling(timeout=30, long_polling_timeout=30)
        except Exception as e:
            print("Polling xatosi:", e, flush=True)


time.sleep(5)


if __name__ == "__main__":
    threading.Thread(target=run_bot, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
