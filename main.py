
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)

BOT_TOKEN = os.getenv("BOT_TOKEN")

PACKAGES = [
    ("60 UC", "uc_60"),
    ("325 UC", "uc_325"),
    ("660 UC", "uc_660"),
    ("1800 UC", "uc_1800"),
    ("3850 UC", "uc_3850"),
    ("8100 UC", "uc_8100"),
]

def main_menu():
    keyboard = []
    for name, code in PACKAGES:
        keyboard.append([
            InlineKeyboardButton(f"💰 {name}", callback_data=code)
        ])

    keyboard.extend([
        [InlineKeyboardButton("📦 Siparişlerim", callback_data="orders")],
        [InlineKeyboardButton("🆘 Yardım", callback_data="help")],
        [InlineKeyboardButton("📜 Sözleşme", callback_data="contract")]
    ])

    return InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "🎮 HABIB UC STORE\n\n"
        "PUBG MOBILE UC MAĞAZASINA HOŞ GELDİN!\n\n"
        "Satın almak istediğin UC paketini seç:",
        reply_markup=main_menu()
    )


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data

    if data.startswith("uc_"):
        package = next(
            (name for name, code in PACKAGES if code == data),
            None
        )

        if package:
            context.user_data.clear()
            context.user_data["package"] = package

            await query.edit_message_text(
                f"🛒 SEÇİLEN PAKET: {package}\n\n"
                "Devam etmek için PUBG Mobile ID numaranı gönder."
            )
            context.user_data["step"] = "player_id"

    elif data == "orders":
        await query.edit_message_text(
            "📦 Sipariş geçmişi henüz etkin değil."
        )

    elif data == "help":
        await query.edit_message_text(
            "🆘 HABIB UC DESTEK\n\n"
            "Destek sistemi hazırlanıyor."
        )

    elif data == "contract":
        keyboard = [[
            InlineKeyboardButton(
                "✅ Sözleşmeyi kabul ediyorum",
                callback_data="accept"
            )
        ]]

        await query.edit_message_text(
            "📜 HABIB UC SÖZLEŞMESİ\n\n"
            "Sipariş bilgileri yalnızca sipariş süreci "
            "için kullanılacaktır.\n"
            "Kart numarası ve güvenlik kodu bot tarafından "
            "istenmez veya saklanmaz.\n\n"
            "Devam etmek için onay ver:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    elif data == "accept":
        context.user_data["accepted"] = True
        await query.edit_message_text(
            "✅ Sözleşme onaylandı.\n"
            "Mağazaya dönmek için /start yaz."
        )

    elif data == "confirm":
        if not context.user_data.get("accepted"):
            await query.edit_message_text(
                "Önce sözleşmeyi onaylamalısın. /start"
            )
            return

        await query.edit_message_text(
            "🧾 SİPARİŞ ÖZETİ\n\n"
            f"UC: {context.user_data.get('package')}\n"
            f"PUBG ID: {context.user_data.get('player_id')}\n\n"
            "Bu demo sürümünde ödeme etkin değil.\n"
            "Gerçek sipariş oluşturulmadı."
        )

        context.user_data.clear()


async def receive_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if context.user_data.get("step") != "player_id":
        return

    player_id = update.message.text.strip()

    if not player_id.isdigit() or not 5 <= len(player_id) <= 20:
        await update.message.reply_text(
            "❌ Geçerli bir PUBG ID gir. Yalnızca rakam kullan."
        )
        return

    context.user_data["player_id"] = player_id
    context.user_data["step"] = None

    keyboard = [[
        InlineKeyboardButton(
            "🟢 MİKTARI ONAYLA",
            callback_data="confirm"
        )
    ], [
        InlineKeyboardButton(
            "❌ İptal",
            callback_data="cancel"
        )
    ]]

    await update.message.reply_text(
        "📋 SİPARİŞ KONTROLÜ\n\n"
        f"🎮 Paket: {context.user_data['package']}\n"
        f"🆔 PUBG ID: {player_id}\n\n"
        "Bilgilerini kontrol et.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "İşlem iptal edildi. /start ile yeniden başlayabilirsin."
    )


async def cancel_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data.clear()
    await query.edit_message_text("❌ İşlem iptal edildi.")


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN ayarlanmamış!")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CallbackQueryHandler(cancel_button, pattern="^cancel$"))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, receive_id))

    print("HABIB UC STORE çalışıyor!")
    app.run_polling()


if __name__ == "__main__":
    main()
