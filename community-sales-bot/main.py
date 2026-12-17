import os
import asyncio
import threading
import sqlite3
import logging
from flask import Flask, jsonify
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("habib-community-bot")
TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "8584344458"))
DB_PATH = os.getenv("DB_PATH", "/tmp/habib_orders.db")
PACKAGES = ["60 UC", "325 UC", "660 UC", "1800 UC", "3850 UC", "8100 UC"]
away_message = "Admin uyuyor. Adminin işi var ve şu anda müsait değil. Admin birazdan gelecek. Admin gelince size yükleme yapacak."
app = Flask(__name__)

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL, username TEXT, pubg_id TEXT NOT NULL,
        package TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Talep alındı',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS media_submissions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL, username TEXT, media_type TEXT NOT NULL,
        file_id TEXT NOT NULL, source_message_id INTEGER NOT NULL,
        related_order_id INTEGER, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    return conn

@app.get("/")
@app.get("/healthz")
def health():
    return jsonify({"ok": True, "service": "HABIB COMMUNITY BOT", "bot_configured": bool(TOKEN)})

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("🛒 UC Talebi Oluştur", callback_data="new")],
        [InlineKeyboardButton("📦 Taleplerim", callback_data="mine"),
         InlineKeyboardButton("ℹ️ Bilgi", callback_data="info")],
        [InlineKeyboardButton("💬 Destek", url="https://t.me/Habib_Community_bot")]
    ]
    await update.message.reply_text(
        "✨ HABIB COMMUNITY\n\nPUBG Mobile UC talep botuna hoş geldiniz.\n"
        "Bu bot şu an DEMO/talep kayıt modundadır; ödeme almaz ve ödeme onayı vermez.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def command_adminnapyiyor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(away_message)


async def command_kaydimilet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat = update.effective_chat
    with db() as conn:
        rows = conn.execute(
            "SELECT id, media_type, file_id, source_message_id, created_at FROM media_submissions WHERE user_id=? ORDER BY id DESC LIMIT 10",
            (user.id,)
        ).fetchall()
    summary = (
        "📥 KULLANICI KAYDI İLETİLDİ"
        f"\nTelegram ID: {user.id}"
        f"\nKullanıcı: @{user.username or '-'}"
        f"\nAd: {user.full_name}"
        f"\nKaynak grup/sohbet ID: {chat.id}"
        f"\nKayıtlı görsel sayısı (son 10): {len(rows)}"
    )
    await context.bot.send_message(ADMIN_ID, summary)
    for row in rows:
        try:
            await context.bot.send_message(
                ADMIN_ID,
                f"Medya kaydı #{row[0]} | Tür: {row[1]} | Mesaj ID: {row[3]} | Tarih: {row[4]}"
            )
            await context.bot.send_photo(ADMIN_ID, row[2]) if row[1] == "photo" else await context.bot.send_document(ADMIN_ID, row[2])
        except Exception as exc:
            log.warning("Could not forward archived media %s: %s", row[0], exc)
    await update.effective_message.reply_text("Kaydın yöneticiye iletildi.")


async def command_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id == ADMIN_ID:
        await update.message.reply_text(away_message)
    else:
        await update.message.reply_text("Yönetici şu anda müsait değil. Lütfen daha sonra tekrar deneyin.")

async def command_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("Bu komut yalnızca yönetici içindir.")
        return
    if not context.args:
        await update.message.reply_text("Kullanım: /id SİPARİŞ_NO")
        return
    try:
        order_id = int(context.args[0])
        with db() as conn:
            row = conn.execute("SELECT id,user_id,username,pubg_id,package,status FROM orders WHERE id=?", (order_id,)).fetchone()
        if not row:
            await update.message.reply_text("Sipariş bulunamadı.")
            return
        await update.message.reply_text(
            f"Talep #{row[0]}\nTelegram ID: {row[1]}\nKullanıcı: @{row[2] or '-'}\n"
            f"PUBG ID: {row[3]}\nPaket: {row[4]}\nDurum: {row[5]}"
        )
    except ValueError:
        await update.message.reply_text("Sipariş numarası sayı olmalıdır.")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("Bu komut yalnızca yönetici içindir.")
        return
    if len(context.args) < 2:
        await update.message.reply_text("Kullanım: /status SİPARİŞ_NO DURUM\nÖrnek: /status 12 Teslim edildi")
        return
    try:
        order_id = int(context.args[0])
        new_status = " ".join(context.args[1:])[:60]
        with db() as conn:
            row = conn.execute("SELECT user_id FROM orders WHERE id=?", (order_id,)).fetchone()
            if row:
                conn.execute("UPDATE orders SET status=? WHERE id=?", (new_status, order_id))
        if not row:
            await update.message.reply_text("Talep bulunamadı.")
            return
        try:
            await context.bot.send_message(row[0], f"Talep #{order_id} durumunuz güncellendi: {new_status}")
        except Exception:
            pass
        await update.message.reply_text(f"#{order_id} durumu güncellendi: {new_status}")
    except ValueError:
        await update.message.reply_text("Geçersiz talep numarası.")

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if q.data == "new":
        context.user_data["step"] = "pubg_id"
        await q.message.reply_text("PUBG Mobile oyuncu ID'nizi gönderin. Şifre veya giriş kodu göndermeyin.")
    elif q.data == "mine":
        with db() as conn:
            rows = conn.execute("SELECT id,package,status FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 10", (q.from_user.id,)).fetchall()
        if not rows:
            await q.message.reply_text("Henüz kayıtlı talebiniz yok.")
        else:
            await q.message.reply_text("\n".join([f"#{r[0]} • {r[1]} • {r[2]}" for r in rows]))
    elif q.data == "info":
        await q.message.reply_text("Bu sürüm yalnızca talep kaydı içindir. Gerçek ödeme, dekont ve finansal işlemler etkin değildir.")

async def media_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    user = update.effective_user
    if message.photo:
        media_type = "photo"
        file_id = message.photo[-1].file_id
    elif message.document:
        mime = (message.document.mime_type or "").lower()
        if not (mime.startswith("image/") or mime == "application/pdf"):
            await message.reply_text("Yalnızca görsel (JPG, PNG vb.) veya PDF dekont gönderebilirsiniz.")
            return
        media_type = "document"
        file_id = message.document.file_id
    else:
        return

    with db() as conn:
        latest = conn.execute("SELECT id FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 1", (user.id,)).fetchone()
        related_order_id = latest[0] if latest else None
        cur = conn.execute("INSERT INTO media_submissions (user_id,username,media_type,file_id,source_message_id,related_order_id) VALUES(?,?,?,?,?,?)",
                           (user.id, user.username, media_type, file_id, message.message_id, related_order_id))
        media_id = cur.lastrowid

    media_label = "PDF" if media_type == "document" and message.document.mime_type == "application/pdf" else "Görsel"
    details = ("📩 YENİ DEKONT / GÖRSEL\nKayıt No: #" + str(media_id) +
               "\nTelegram ID: " + str(user.id) + "\nKullanıcı: @" + (user.username or "-") +
               "\nİlgili son talep: #" + (str(related_order_id) if related_order_id else "-") +
               "\nTür: " + media_label)
    try:
        await context.bot.send_message(ADMIN_ID, details)
        await context.bot.copy_message(chat_id=ADMIN_ID, from_chat_id=message.chat_id, message_id=message.message_id)
        await message.reply_text("Görsel/dekont kaydedildi ve yöneticiye iletildi.")
    except Exception as exc:
        log.exception("Media forwarding failed: %s", exc)
        await message.reply_text("Gönderi kaydedildi ancak yöneticiye iletilemedi. Lütfen daha sonra tekrar deneyin.")


async def group_auto_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    if message:
        await message.reply_text(away_message)


async def text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    step = context.user_data.get("step")
    value = (update.message.text or "").strip()
    if step == "pubg_id":
        if not value.isdigit() or not (6 <= len(value) <= 20):
            await update.message.reply_text("Lütfen geçerli oyuncu ID'nizi yalnızca rakamlarla gönderin.")
            return
        context.user_data["pubg_id"] = value
        context.user_data["step"] = "package"
        keyboard = [[InlineKeyboardButton(p, callback_data=f"pkg:{i}")] for i, p in enumerate(PACKAGES)]
        await update.message.reply_text("İstediğiniz paketi seçin:", reply_markup=InlineKeyboardMarkup(keyboard))
    elif step == "package":
        await update.message.reply_text("Lütfen paket seçimini aşağıdaki butonlardan yapın.")
    else:
        await update.message.reply_text("Menüyü açmak için /start yazın.")

async def package_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not q.data.startswith("pkg:"):
        return
    pubg_id = context.user_data.get("pubg_id")
    if not pubg_id:
        await q.message.reply_text("Önce /start ile yeniden başlayın.")
        return
    try:
        package = PACKAGES[int(q.data.split(":")[1])]
    except (ValueError, IndexError):
        await q.message.reply_text("Paket seçimi geçersiz.")
        return
    user = q.from_user
    with db() as conn:
        cur = conn.execute("INSERT INTO orders(user_id,username,pubg_id,package) VALUES(?,?,?,?)",
                           (user.id, user.username, pubg_id, package))
        order_id = cur.lastrowid
    context.user_data.clear()
    await q.message.reply_text(
        f"Talebiniz kaydedildi.\nTalep No: #{order_id}\nPUBG ID: {pubg_id}\nPaket: {package}\n"
        "Durum: Talep alındı\n\nBu bir DEMO talep kaydıdır; ödeme alınmamıştır."
    )
    try:
        await context.bot.send_message(
            ADMIN_ID,
            f"🆕 Yeni UC talebi #{order_id}\nTelegram ID: {user.id}\nKullanıcı: @{user.username or '-'}\n"
            f"PUBG ID: {pubg_id}\nPaket: {package}\nDurum: Talep alındı\n"
            f"Detay: /id {order_id}"
        )
    except Exception as exc:
        log.warning("Admin notification failed: %s", exc)

async def post_init(application: Application):
    log.info("Telegram bot started.")

def run_bot():
    # Flask runs in the main thread; create a dedicated event loop for Telegram polling.
    asyncio.set_event_loop(asyncio.new_event_loop())
    if not TOKEN:
        log.warning("BOT_TOKEN is missing; health endpoint remains available.")
        return
    application = Application.builder().token(TOKEN).post_init(post_init).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("admin", command_admin))
    application.add_handler(CommandHandler("adminnapiyor", command_adminnapyiyor))
    application.add_handler(CommandHandler("kaydimilet", command_kaydimilet))
    application.add_handler(CommandHandler("id", command_id))
    application.add_handler(CommandHandler("status", status))
    application.add_handler(CallbackQueryHandler(package_button, pattern=r"^pkg:"))
    application.add_handler(CallbackQueryHandler(buttons))
    application.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL, media_message))
    application.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.TEXT & ~filters.COMMAND, group_auto_reply))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_message))
    application.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    threading.Thread(
        target=lambda: app.run(host="0.0.0.0", port=port, use_reloader=False),
        daemon=True,
    ).start()
    run_bot()
