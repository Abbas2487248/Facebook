import asyncio
import logging
import os
import re
from urllib.parse import urlparse

import yt_dlp
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("fb-tg")
TOKEN = os.getenv("BOT_TOKEN", "")
OWNER = os.getenv("OWNER_ID", "")
RTMP = os.getenv("TELEGRAM_RTMP_URL", "").rstrip("/")
KEY = os.getenv("TELEGRAM_STREAM_KEY", "")
page_url = None
proc = None
lock = asyncio.Lock()

def allowed(update):
    u = update.effective_user
    return bool(u and OWNER.isdigit() and u.id == int(OWNER))

def kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("▶️ تشغيل البث", callback_data="start")],
        [InlineKeyboardButton("⏹ إيقاف البث", callback_data="stop"),
         InlineKeyboardButton("📊 الحالة", callback_data="status")]
    ])

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if allowed(update):
        await update.message.reply_text("🎥 أرسل رابط بث Facebook العام، ثم اضغط تشغيل.", reply_markup=kb())

async def receive_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global page_url
    if not allowed(update) or not update.message or not update.message.text:
        return
    m = re.search(r"https?://\S+", update.message.text)
    if not m:
        return
    candidate = m.group(0).rstrip(".,)")
    host = (urlparse(candidate).hostname or "").lower()
    if host != "fb.watch" and host != "facebook.com" and not host.endswith(".facebook.com"):
        await update.message.reply_text("أرسل رابط Facebook أو fb.watch فقط.")
        return
    page_url = candidate
    await update.message.reply_text("✅ تم حفظ الرابط. اضغط تشغيل.", reply_markup=kb())

def get_media_url(url):
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "format": "best"}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
        direct = info.get("url") if info else None
        if direct:
            return direct
        fs = [f for f in (info or {}).get("formats", []) if f.get("url")]
        if not fs:
            raise RuntimeError("لم يرجع Facebook رابط فيديو قابل للبث.")
        fs.sort(key=lambda f: (f.get("height") or 0, f.get("tbr") or 0), reverse=True)
        return fs[0]["url"]

async def start_stream(chat_id, context):
    global proc
    async with lock:
        if proc and proc.returncode is None:
            await context.bot.send_message(chat_id, "البث يعمل بالفعل.")
            return
        if not page_url:
            await context.bot.send_message(chat_id, "أرسل رابط Facebook أولاً.")
            return
        if not RTMP or not KEY:
            await context.bot.send_message(chat_id, "إعدادات RTMP ناقصة في GitHub Secrets.")
            return
        await context.bot.send_message(chat_id, "⏳ أفحص رابط Facebook...")
        try:
            media = await asyncio.to_thread(get_media_url, page_url)
            proc = await asyncio.create_subprocess_exec(
                "ffmpeg", "-hide_banner", "-loglevel", "warning",
                "-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5",
                "-i", media, "-map", "0:v?", "-map", "0:a?",
                "-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-c:a", "aac", "-b:a", "128k", "-f", "flv", RTMP + "/" + KEY,
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            await asyncio.sleep(4)
            if proc.returncode is not None:
                proc = None
                await context.bot.send_message(chat_id, "❌ FFmpeg توقف مباشرة. تحقق من RTMP ومن جلسة البث في Telegram.")
            else:
                await context.bot.send_message(chat_id, "🟢 بدأ إرسال البث إلى Telegram. إذا طلب Telegram تأكيد بدء البث، أكّده من القناة.")
        except Exception as e:
            log.exception("start failed")
            await context.bot.send_message(chat_id, "❌ تعذّر استخراج بث Facebook: " + str(e)[:500])

async def stop_stream(chat_id, context):
    global proc
    async with lock:
        if not proc or proc.returncode is not None:
            proc = None
            await context.bot.send_message(chat_id, "البث متوقف.")
            return
        proc.terminate()
        try:
            await asyncio.wait_for(proc.wait(), timeout=8)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
        proc = None
        await context.bot.send_message(chat_id, "⏹ تم إيقاف إرسال البث.")

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q:
        return
    if not allowed(update):
        await q.answer("غير مصرح", show_alert=True)
        return
    await q.answer()
    if q.data == "start":
        await start_stream(q.message.chat_id, context)
    elif q.data == "stop":
        await stop_stream(q.message.chat_id, context)
    elif q.data == "status":
        running = bool(proc and proc.returncode is None)
        await q.message.reply_text("🟢 البث يعمل." if running else "🔴 البث متوقف.", reply_markup=kb())

async def main():
    if not TOKEN or not OWNER.isdigit():
        raise SystemExit("Set BOT_TOKEN and numeric OWNER_ID secrets.")
    if not RTMP or not KEY:
        log.warning("RTMP secrets are not configured.")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receive_link))
    await app.initialize()
    await app.start()
    await app.updater.start_polling(drop_pending_updates=True)
    log.info("Control bot is online.")
    try:
        await asyncio.Event().wait()
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()

if __name__ == "__main__":
    asyncio.run(main())
