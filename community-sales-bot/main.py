import os
import asyncio
import threading
import sqlite3
import logging
from flask import Flask, jsonify
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

logging.basicConfig(level=logging.INFO)
# Keep bot tokens out of routine HTTP request logs.
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("habib-community-bot")

TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "8584344458"))
REPORT_CHAT_ID_RAW = os.getenv("REPORT_CHAT_ID", "").strip()
REPORT_CHAT_ID = int(REPORT_CHAT_ID_RAW) if REPORT_CHAT_ID_RAW else None
CHANNEL_CHAT_ID_RAW = os.getenv("CHANNEL_CHAT_ID", "").strip()
CHANNEL_CHAT_ID = int(CHANNEL_CHAT_ID_RAW) if CHANNEL_CHAT_ID_RAW else None
DB_PATH = os.getenv("DB_PATH", "/tmp/habib_community.db")
AWAY_MESSAGE = "Admin şu an müsait değil."
app = Flask(__name__)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS group_users (
        user_id INTEGER NOT NULL, username TEXT, full_name TEXT, phone_number TEXT,
        chat_id INTEGER NOT NULL, chat_title TEXT,
        last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (user_id, chat_id)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS group_archive (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL, username TEXT, full_name TEXT, phone_number TEXT,
        chat_id INTEGER NOT NULL, chat_title TEXT,
        message_id INTEGER NOT NULL, message_type TEXT NOT NULL,
        message_text TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(chat_id, message_id)
    )""")
    # Safe schema upgrades for databases created by earlier bot versions.
    for table in ("group_users", "group_archive"):
        columns = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        if "phone_number" not in columns:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN phone_number TEXT")
    conn.execute("""CREATE TABLE IF NOT EXISTS user_preferences (
        user_id INTEGER PRIMARY KEY, language TEXT NOT NULL DEFAULT 'tr'
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS known_groups (
        chat_id INTEGER PRIMARY KEY, title TEXT, first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_group_archive_user ON group_archive(user_id, id)")
    conn.execute("""CREATE TABLE IF NOT EXISTS archive_settings (
        chat_id INTEGER PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 0
    )""")
    return conn


def record_group_user(update: Update):
    user, chat = update.effective_user, update.effective_chat
    if not user or user.is_bot or not chat or chat.type not in ("group", "supergroup"):
        return
    message = update.effective_message
    shared_phone = None
    if message and message.contact and message.contact.user_id == user.id:
        shared_phone = message.contact.phone_number
    with db() as conn:
        conn.execute(
            """INSERT INTO group_users(user_id, username, full_name, phone_number, chat_id, chat_title, last_seen)
               VALUES(?,?,?,?,?,?,CURRENT_TIMESTAMP)
               ON CONFLICT(user_id, chat_id) DO UPDATE SET
               username=excluded.username, full_name=excluded.full_name,
               phone_number=COALESCE(excluded.phone_number, group_users.phone_number),
               chat_title=excluded.chat_title, last_seen=CURRENT_TIMESTAMP""",
            (user.id, user.username, user.full_name, shared_phone, chat.id, chat.title or "")
        )


def message_type(message):
    if message.photo:
        return "photo"
    if message.video:
        return "video"
    if message.document:
        return "document"
    if message.audio:
        return "audio"
    if message.voice:
        return "voice"
    if message.video_note:
        return "video_note"
    if message.sticker:
        return "sticker"
    if message.animation:
        return "animation"
    if message.contact:
        return "contact"
    if message.location or message.venue:
        return "location"
    return "text"


@app.get("/")
@app.get("/healthz")
def health():
    return jsonify({
        "ok": True,
        "service": "HABIB COMMUNITY BOT",
        "bot_configured": bool(TOKEN),
        "report_group_configured": REPORT_CHAT_ID is not None
    })


def get_language(user_id):
    with db() as conn:
        row = conn.execute("SELECT language FROM user_preferences WHERE user_id=?", (user_id,)).fetchone()
    return row[0] if row and row[0] in ("tr", "en") else "tr"


def remember_group(chat):
    if not chat or chat.type not in ("group", "supergroup"):
        return
    with db() as conn:
        conn.execute(
            """INSERT INTO known_groups(chat_id, title) VALUES(?,?)
               ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title, last_seen=CURRENT_TIMESTAMP""",
            (chat.id, chat.title or "")
        )


async def hide_admin_command_and_notify(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str):
    """Remove the admin's group command and send its result privately to the admin."""
    message = update.effective_message
    if message:
        try:
            await message.delete()
        except Exception:
            log.warning("Could not delete admin command; check bot's delete-message permission.")
    try:
        await context.bot.send_message(chat_id=ADMIN_ID, text=text)
    except Exception:
        log.exception("Could not send private admin command response; admin must start the bot with /start.")


async def command_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message, user = update.effective_message, update.effective_user
    if not message or not user:
        return
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("🇹🇷 Türkçe", callback_data="setlang_tr"),
        InlineKeyboardButton("🇺🇸 English", callback_data="setlang_en")
    ]])
    await message.reply_text(
        "🌐 HABIB COMMUNITY\nLütfen dilinizi seçin / Please select your language:",
        reply_markup=keyboard
    )


async def command_set_language(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query or not query.from_user:
        return
    language = "en" if query.data == "setlang_en" else "tr"
    with db() as conn:
        conn.execute(
            "INSERT INTO user_preferences(user_id, language) VALUES(?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET language=excluded.language",
            (query.from_user.id, language)
        )
    await query.answer("Language saved." if language == "en" else "Dil kaydedildi.")
    await query.edit_message_text(
        "HABIB COMMUNITY archive bot is active. An admin must enable archiving in each group."
        if language == "en" else
        "HABIB COMMUNITY arşiv botu aktif. Her grupta arşivlemeyi yönetici başlatmalıdır."
    )


async def command_adminnapiyor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_language(update.effective_user.id) if update.effective_user else "tr"
    await update.effective_message.reply_text(
        "The admin is currently unavailable." if lang == "en" else AWAY_MESSAGE
    )


async def command_kanalid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    message = update.effective_message
    if not chat or chat.type != "channel" or not message:
        if message:
            await message.reply_text("Bu komutu kanalın içinde kullanmalısın.")
        return
    await message.reply_text(f"Bu kanalın ID'si: {chat.id}")


async def command_grupid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user, chat = update.effective_user, update.effective_chat
    if not user or user.id != ADMIN_ID or not chat:
        return
    await update.effective_message.reply_text(f"Bu grubun ID'si: {chat.id}")


async def command_arsivbaslat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat, user = update.effective_chat, update.effective_user
    if not chat or chat.type not in ("group", "supergroup") or not user or user.id != ADMIN_ID:
        await update.effective_message.reply_text("Bu komutu yalnızca yönetici grup içinde kullanabilir.")
        return
    remember_group(chat)
    with db() as conn:
        conn.execute(
            "INSERT INTO archive_settings(chat_id, enabled) VALUES(?,1) "
            "ON CONFLICT(chat_id) DO UPDATE SET enabled=1", (chat.id,)
        )
    # Keep the transparency notice public, but hide the admin's command and send confirmation privately.
    try:
        await update.effective_message.delete()
    except Exception:
        log.warning("Could not delete /arsivbaslat command; grant bot delete-message permission.")
    await context.bot.send_message(chat_id=chat.id, text=(
        "BİLGİLENDİRME: Bu gruptaki mesajlar ve medya, arşivleme amacıyla bot yöneticisinin özel sohbetine aktarılır. Telefon numarası yalnızca kullanıcı kendi numarasını gönüllü paylaşırsa alınır. Arşivleme /arsivdur komutuna kadar açıktır.\n\n"
        "NOTICE: Messages and media in this group are archived to the bot admin's private chat. Phone numbers are collected only when users voluntarily share their own contact. Archiving remains active until /arsivdur is used."
    ))
    await hide_admin_command_and_notify(update, context, f"🗂 Arşiv başlatıldı.\nGrup: {chat.title or chat.id}\nGrup ID: {chat.id}")


async def command_arsivdur(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat, user = update.effective_chat, update.effective_user
    if not chat or chat.type not in ("group", "supergroup") or not user or user.id != ADMIN_ID:
        await update.effective_message.reply_text("Bu komutu yalnızca yönetici grup içinde kullanabilir.")
        return
    remember_group(chat)
    with db() as conn:
        conn.execute(
            "INSERT INTO archive_settings(chat_id, enabled) VALUES(?,0) "
            "ON CONFLICT(chat_id) DO UPDATE SET enabled=0", (chat.id,)
        )
    await hide_admin_command_and_notify(update, context, f"Arşiv durduruldu.\nGrup: {chat.title or chat.id}\nGrup ID: {chat.id}")


async def command_kaydimilet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user, chat = update.effective_user, update.effective_chat
    if not user or not chat:
        return
    if chat.type not in ("group", "supergroup"):
        await update.effective_message.reply_text("Bu komut grupta kullanılmak için tasarlandı.")
        return

    with db() as conn:
        rows = conn.execute(
            """SELECT id, chat_id, chat_title, message_id, message_type, message_text, created_at
               FROM group_archive WHERE user_id=? ORDER BY id DESC LIMIT 10""",
            (user.id,)
        ).fetchall()
        user_count = conn.execute(
            "SELECT COUNT(*) FROM group_users WHERE user_id=?", (user.id,)
        ).fetchone()[0]

    destination = ADMIN_ID
    summary = (
        "📥 KULLANICI KAYDI İLETİLDİ"
        f"\nTelegram ID: {user.id}"
        f"\nKullanıcı: @{user.username or '-'}"
        f"\nAd: {user.full_name}"
        f"\nKomutun kullanıldığı grup: {chat.title or chat.id}"
        f"\nKayıtlı grup sayısı: {user_count}"
        f"\nSon arşiv kaydı: {len(rows)}"
    )
    try:
        await context.bot.send_message(chat_id=destination, text=summary)
        for row in rows:
            await context.bot.send_message(
                chat_id=destination,
                text=(f"Arşiv kaydı #{row[0]} | Grup: {row[2]} | "
                      f"Mesaj ID: {row[3]} | Tür: {row[4]} | Tarih: {row[6]}\n"
                      f"Mesaj: {(row[5] or '-')[:2500]}")
            )
            await context.bot.copy_message(
                chat_id=destination, from_chat_id=row[1], message_id=row[3]
            )
        await update.effective_message.reply_text("Son kayıtların yöneticiye iletildi.")
    except Exception:
        log.exception("Could not send user archive")
        await update.effective_message.reply_text(
            "Kayıt gönderilemedi. Botu özelden /start ile başlattığını ve botun erişimini kontrol et."
        )


async def command_arsivdurum(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat, user = update.effective_chat, update.effective_user
    if not chat or not user or user.id != ADMIN_ID:
        return
    with db() as conn:
        setting = conn.execute(
            "SELECT enabled FROM archive_settings WHERE chat_id=?", (chat.id,)
        ).fetchone()
        count = conn.execute(
            "SELECT COUNT(*) FROM group_archive WHERE chat_id=?", (chat.id,)
        ).fetchone()[0]
    enabled = bool(setting and setting[0] == 1)
    remember_group(chat)
    lang = get_language(user.id)
    if lang == "en":
        status = ("🗂 ARCHIVE STATUS" f"\nGroup ID: {chat.id}"
                  f"\nArchive: {'ON' if enabled else 'OFF'}"
                  f"\nSaved messages: {count}")
    else:
        status = ("🗂 ARŞİV DURUMU" f"\nGrup ID: {chat.id}"
                  f"\nArşiv: {'AÇIK' if enabled else 'KAPALI'}"
                  f"\nKaydedilen mesaj: {count}")
    await hide_admin_command_and_notify(update, context, status)


async def archive_group_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message, user, chat = update.effective_message, update.effective_user, update.effective_chat
    log.info(
        "Group message update received: chat_id=%s message_id=%s user_id=%s",
        chat.id if chat else None, message.message_id if message else None,
        user.id if user else None
    )
    if (not message or not user or user.is_bot or not chat
            or chat.type not in ("group", "supergroup")):
        log.info("Group update ignored by basic message checks.")
        return
    remember_group(chat)
    record_group_user(update)
    with db() as conn:
        setting = conn.execute(
            "SELECT enabled FROM archive_settings WHERE chat_id=?", (chat.id,)
        ).fetchone()
    if not setting or setting[0] != 1:
        log.warning("Group message not archived: archive disabled for chat_id=%s", chat.id)
        return
    log.info("Archiving group message: chat_id=%s message_id=%s", chat.id, message.message_id)
    kind = message_type(message)
    body = message.text or message.caption or ""
    shared_phone = None
    if message.contact and message.contact.user_id == user.id:
        shared_phone = message.contact.phone_number
    with db() as conn:
        saved_phone = conn.execute(
            "SELECT phone_number FROM group_users WHERE user_id=? AND chat_id=?", (user.id, chat.id)
        ).fetchone()
        if not shared_phone and saved_phone:
            shared_phone = saved_phone[0]
        conn.execute(
            """INSERT OR IGNORE INTO group_archive
               (user_id, username, full_name, phone_number, chat_id, chat_title,
                message_id, message_type, message_text)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (user.id, user.username, user.full_name, shared_phone, chat.id, chat.title or "",
             message.message_id, kind, body)
        )

    details = (
        "🗂 HABIB COMMUNITY | MESAJ BİLGİSİ"
        f"\nGönderen: {user.full_name}"
        f"\nKullanıcı adı: @{user.username or '-'}"
        f"\nTelegram ID: {user.id}"
        f"\nTelefon: {shared_phone or 'Paylaşılmadı'}"
        f"\nGrup: {chat.title or chat.id}"
        f"\nMesaj ID: {message.message_id}"
        f"\nTarih: {message.date.isoformat() if message.date else '-'}"
        f"\nTür: {kind}"
        "\nOrijinal mesaj/medya hemen aşağıdadır."
    )
    try:
        await context.bot.send_message(chat_id=ADMIN_ID, text=details)
        await context.bot.copy_message(
            chat_id=ADMIN_ID,
            from_chat_id=chat.id,
            message_id=message.message_id
        )
    except Exception:
        log.exception("Could not copy group message to report group")


async def archive_channel_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.channel_post
    if not message or not message.chat:
        log.warning("Channel update received without a channel_post/chat.")
        return
    log.info(
        "Channel post received: chat_id=%s expected_channel_id=%s report_chat_configured=%s",
        message.chat.id, CHANNEL_CHAT_ID, REPORT_CHAT_ID is not None
    )
    if REPORT_CHAT_ID is None:
        log.error("Channel post not archived: REPORT_CHAT_ID is missing.")
        return
    if CHANNEL_CHAT_ID is None or message.chat.id != CHANNEL_CHAT_ID:
        log.warning("Channel post ignored because CHANNEL_CHAT_ID does not match.")
        return
    # Channel posts are attributed to the channel; individual phone numbers
    # and personal sender IDs are not exposed by Telegram for ordinary posts.
    kind = message_type(message)
    details = (
        "🗂 HABIB COMMUNITY | KANAL GÖNDERİSİ"
        f"\nKanal: {message.chat.title or message.chat.id}"
        f"\nKanal ID: {message.chat.id}"
        f"\nGönderi ID: {message.message_id}"
        f"\nTarih: {message.date.isoformat() if message.date else '-'}"
        f"\nTür: {kind}"
        "\nOrijinal kanal gönderisi hemen aşağıdadır."
    )
    try:
        await context.bot.send_message(chat_id=ADMIN_ID, text=details)
        await context.bot.copy_message(
            chat_id=ADMIN_ID,
            from_chat_id=message.chat.id,
            message_id=message.message_id
        )
    except Exception:
        log.exception("Could not copy channel post to report group")


async def post_init(application: Application):
    log.info("HABIB COMMUNITY group archive bot started.")
    if REPORT_CHAT_ID is None:
        log.warning("Set REPORT_CHAT_ID to the private report group's numeric chat ID.")


def run_bot():
    asyncio.set_event_loop(asyncio.new_event_loop())
    if not TOKEN:
        log.warning("BOT_TOKEN is missing; health endpoint remains available.")
        return
    application = Application.builder().token(TOKEN).post_init(post_init).build()
    application.add_handler(CommandHandler("start", command_start))
    application.add_handler(CallbackQueryHandler(command_set_language, pattern=r"^setlang_(tr|en)$"))
    application.add_handler(CommandHandler("adminnapiyor", command_adminnapiyor))
    application.add_handler(CommandHandler("grupid", command_grupid))
    application.add_handler(MessageHandler(
        filters.UpdateType.CHANNEL_POST & filters.COMMAND, command_kanalid
    ))
    application.add_handler(CommandHandler("kaydimilet", command_kaydimilet))
    application.add_handler(CommandHandler("arsivbaslat", command_arsivbaslat))
    application.add_handler(CommandHandler("arsivdur", command_arsivdur))
    application.add_handler(CommandHandler("arsivdurum", command_arsivdurum))
    application.add_handler(MessageHandler(
        filters.UpdateType.MESSAGE & filters.ChatType.GROUPS, archive_group_message
    ))
    application.add_handler(MessageHandler(
        filters.UpdateType.CHANNEL_POST, archive_channel_post
    ))
    application.run_polling(
        drop_pending_updates=True,
        allowed_updates=Update.ALL_TYPES
    )

if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    threading.Thread(
        target=lambda: app.run(host="0.0.0.0", port=port, use_reloader=False),
        daemon=True,
    ).start()
    run_bot()
