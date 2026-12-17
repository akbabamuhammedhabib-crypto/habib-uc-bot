import os
import asyncio
import threading
import sqlite3
import logging
from flask import Flask, jsonify
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("habib-community-bot")
TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "8584344458"))
DB_PATH = os.getenv("DB_PATH", "/tmp/habib_community.db")
AWAY_MESSAGE = (
    "Admin uyuyor. Adminin işi var. Admin şu anda müsait değil. "
    "Admin birazdan gelecek. Admin gelince size yükleme yapacak."
)
app = Flask(__name__)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS group_users (
        user_id INTEGER NOT NULL,
        username TEXT,
        full_name TEXT,
        chat_id INTEGER NOT NULL,
        chat_title TEXT,
        last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (user_id, chat_id)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS group_media (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        username TEXT,
        full_name TEXT,
        chat_id INTEGER NOT NULL,
        chat_title TEXT,
        message_id INTEGER NOT NULL,
        media_type TEXT NOT NULL,
        file_id TEXT NOT NULL,
        caption TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    return conn


def record_group_user(update: Update):
    user = update.effective_user
    chat = update.effective_chat
    if not user or not chat or chat.type not in ("group", "supergroup"):
        return
    with db() as conn:
        conn.execute(
            """INSERT INTO group_users(user_id, username, full_name, chat_id, chat_title, last_seen)
               VALUES(?,?,?,?,?,CURRENT_TIMESTAMP)
               ON CONFLICT(user_id, chat_id) DO UPDATE SET
               username=excluded.username, full_name=excluded.full_name,
               chat_title=excluded.chat_title, last_seen=CURRENT_TIMESTAMP""",
            (user.id, user.username, user.full_name, chat.id, chat.title or "")
        )


@app.get("/")
@app.get("/healthz")
def health():
    return jsonify({"ok": True, "service": "HABIB COMMUNITY BOT", "bot_configured": bool(TOKEN)})


async def command_adminnapiyor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(AWAY_MESSAGE)


async def command_kaydimilet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat = update.effective_chat
    if not user or not chat:
        return
    if chat.type not in ("group", "supergroup"):
        await update.effective_message.reply_text("Bu komut grupta kullanılmak için tasarlandı.")
        return

    with db() as conn:
        rows = conn.execute(
            """SELECT id, chat_title, message_id, media_type, file_id, caption, created_at
               FROM group_media WHERE user_id=? ORDER BY id DESC LIMIT 10""",
            (user.id,)
        ).fetchall()
        user_count = conn.execute(
            "SELECT COUNT(*) FROM group_users WHERE user_id=?", (user.id,)
        ).fetchone()[0]

    summary = (
        "📥 KULLANICI KAYDI İLETİLDİ"
        f"\nTelegram ID: {user.id}"
        f"\nKullanıcı: @{user.username or '-'}"
        f"\nAd: {user.full_name}"
        f"\nKomutun kullanıldığı grup: {chat.title or chat.id}"
        f"\nKayıtlı olduğu grup sayısı: {user_count}"
        f"\nArşivlenen görsel (son 10): {len(rows)}"
    )
    try:
        await context.bot.send_message(chat_id=ADMIN_ID, text=summary)
        for row in rows:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=f"Görsel kaydı #{row[0]} | Grup: {row[1]} | Mesaj ID: {row[2]} | Tarih: {row[6]}\nAçıklama: {row[5] or '-'}"
            )
            if row[3] == "photo":
                await context.bot.send_photo(chat_id=ADMIN_ID, photo=row[4], caption=(row[5] or "")[:900])
            else:
                await context.bot.send_document(chat_id=ADMIN_ID, document=row[4], caption=(row[5] or "")[:900])
        await update.effective_message.reply_text("Kaydın ve arşivlenen son 10 görselin yöneticiye iletildi.")
    except Exception:
        log.exception("Could not send user archive to admin")
        await update.effective_message.reply_text(
            "Kayıt yöneticiye gönderilemedi. Yönetici botla özel sohbeti başlatmış olmalı."
        )


async def group_media(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat
    if not message or not user or not chat or chat.type not in ("group", "supergroup"):
        return
    record_group_user(update)

    media_type = None
    file_id = None
    if message.photo:
        media_type = "photo"
        file_id = message.photo[-1].file_id
    elif message.document and (message.document.mime_type or "").lower().startswith("image/"):
        media_type = "document"
        file_id = message.document.file_id
    if not file_id:
        return

    with db() as conn:
        cur = conn.execute(
            """INSERT INTO group_media
               (user_id, username, full_name, chat_id, chat_title, message_id, media_type, file_id, caption)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (user.id, user.username, user.full_name, chat.id, chat.title or "",
             message.message_id, media_type, file_id, message.caption or "")
        )
        media_id = cur.lastrowid

    try:
        await context.bot.send_message(
            ADMIN_ID,
            f"🖼️ Yeni grup görseli kaydedildi\nKayıt: #{media_id}\nTelegram ID: {user.id}"
            f"\nKullanıcı: @{user.username or '-'}\nGrup: {chat.title or chat.id}"
        )
        await context.bot.copy_message(
            chat_id=ADMIN_ID, from_chat_id=chat.id, message_id=message.message_id
        )
    except Exception:
        log.exception("Admin media notification failed")


async def group_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    chat = update.effective_chat
    if not message or not chat or chat.type not in ("group", "supergroup"):
        return
    record_group_user(update)


async def group_other(update: Update, context: ContextTypes.DEFAULT_TYPE):
    record_group_user(update)


async def post_init(application: Application):
    log.info("HABIB COMMUNITY group archive bot started.")


def run_bot():
    asyncio.set_event_loop(asyncio.new_event_loop())
    if not TOKEN:
        log.warning("BOT_TOKEN is missing; health endpoint remains available.")
        return
    application = Application.builder().token(TOKEN).post_init(post_init).build()
    application.add_handler(CommandHandler("adminnapiyor", command_adminnapiyor))
    application.add_handler(CommandHandler("kaydimilet", command_kaydimilet))
    application.add_handler(MessageHandler(
        filters.ChatType.GROUPS & (filters.PHOTO | filters.Document.IMAGE), group_media
    ))
    application.add_handler(MessageHandler(
        filters.ChatType.GROUPS & filters.TEXT & ~filters.COMMAND, group_text
    ))
    application.add_handler(MessageHandler(
        filters.ChatType.GROUPS & ~filters.COMMAND, group_other
    ))
    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    threading.Thread(
        target=lambda: app.run(host="0.0.0.0", port=port, use_reloader=False),
        daemon=True,
    ).start()
    run_bot()
