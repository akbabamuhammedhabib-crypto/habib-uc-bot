
import logging
import os
import secrets

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

PACKAGES = {
    "60": "60 UC",
    "325": "325 UC",
    "660": "660 UC",
    "1800": "1800 UC",
    "3850": "3850 UC",
    "8100": "8100 UC",
}

# Demo kodları. Gerçek kullanım için kalıcı veritabanı gerekir.
DISCOUNT_CODES = {
    "HABIBX7Q29",
    "HABIBK8M42",
    "HABIBP5Z81",
    "HABIBR9T36",
    "HABIBN4Y72",
    "HABIBD6W83",
    "HABIBF2J95",
    "HABIBC8V41",
    "HABIBM3L67",
    "HABIBT9G24",
    "HABIBQ5H82",
    "HABIBY7N36",
    "HABIBZ4K91",
    "HABIBW8P53",
    "HABIBJ2R76",
    "HABIBL6X48",
    "HABIBG9D25",
    "HABIBV3F87",
    "HABIBC5M19",
    "HABIBN8T62",
    "HABIBR4Y93",
    "HABIBP7K31",
    "HABIBX2W85",
    "HABIBD9L46",
    "HABIBF6Q28",
    "HABIBM8Z73",
    "HABIBT3C94",
    "HABIBK5V16",
    "HABIBY9J42",
    "HABIBQ2N68",
    "HABIBW6G31",
    "HABIBL9P57",
    "HABIBZ3D84",
    "HABIBJ7X25",
    "HABIBV8R62",
    "HABIBC4T91",
    "HABIBN5F37",
    "HABIBP9M82",
    "HABIBG2K64",
    "HABIBD7Y18",
    "HABIBX5L93",
    "HABIBR8Q26",
    "HABIBT6W41",
    "HABIBF3N75",
    "HABIBK9C52",
    "HABIBM4J87",
    "HABIBY2V39",
    "HABIBQ8D61",
    "HABIBZ6P24",
    "HABIBW3R95",
    "HABIBJ5G72",
    "HABIBL8X14",
    "HABIBC2M67",
    "HABIBV9T43",
    "HABIBN3K86",
    "HABIBP6Y21",
    "HABIBD4F98",
    "HABIBR7L35",
    "HABIBX9Q62",
    "HABIBT2C48",
    "HABIBG5W73",
    "HABIBK3N91",
    "HABIBM7V26",
    "HABIBY4J85",
    "HABIBQ6P32",
    "HABIBZ8R57",
    "HABIBW2D69",
    "HABIBJ9T41",
    "HABIBL3F78",
    "HABIBC7X25",
    "HABIBV5M93",
    "HABIBN9G14",
    "HABIBP2R68",
    "HABIBD8K35",
    "HABIBF5Y72",
    "HABIBX3C91",
    "HABIBR6V24",
    "HABIBT8J57",
    "HABIBG4Q83",
    "HABIBK7L16",
    "HABIBM2W49",
    "HABIBY8N63",
    "HABIBQ3F95",
    "HABIBZ5M27",
    "HABIBW9K42",
    "HABIBJ4P81",
    "HABIBL7D36",
    "HABIBC3R59",
    "HABIBV6X12",
    "HABIBN2T84",
    "HABIBP8G43",
    "HABIBD5J97",
    "HABIBF9M31",
    "HABIBX4N76",
    "HABIBR2K58",
    "HABIBT5Y93",
    "HABIBG8C24",
    "HABIBK4Q67",
}

# Bu demo oturumunda kullanılan kodları tutar.
# Sunucu yeniden başlarsa sıfırlanır.
used_codes = set()


def main_keyboard():
    rows = []
    package_items = list(PACKAGES.items())

    for i in range(0, len(package_items), 2):
        row = []

        for amount, label in package_items[i:i + 2]:
            row.append(
                InlineKeyboardButton(
                    label,
                    callback_data=f"package:{amount}",
                )
            )

        rows.append(row)

    rows.append([
        InlineKeyboardButton(
            "İndirim kodu",
            callback_data="discount",
        )
    ])

    rows.append([
        InlineKeyboardButton(
            "İptal",
            callback_data="cancel",
        )
    ])

    return InlineKeyboardMarkup(rows)


async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    context.user_data.clear()

    await update.effective_message.reply_text(
        "🐤 HABIB UC BOT\n\n"
        "Mağazamıza hoş geldin!\n"
        "Lütfen bir UC paketi seç.\n\n"
        "Bu sürüm demo amaçlıdır.",
        reply_markup=main_keyboard(),
    )


async def cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    context.user_data.clear()

    await update.effective_message.reply_text(
        "İşlem iptal edildi.\n"
        "Yeniden başlamak için /start yaz."
    )


async def callback_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query
    await query.answer()

    data = query.data or ""

    if data.startswith("package:"):
        amount = data.split(":", 1)[1]

        if amount not in PACKAGES:
            await query.edit_message_text(
                "Geçersiz paket. /start ile yeniden başla."
            )
            return

        context.user_data.clear()
        context.user_data["package"] = amount
        context.user_data["stage"] = "player_id"

        await query.edit_message_text(
            f"Seçilen paket: {PACKAGES[amount]}\n\n"
            "Şimdi PUBG Mobile oyuncu ID'ni gönder.\n"
            "İptal etmek için /cancel yaz."
        )
        return

    if data == "discount":
        context.user_data["stage"] = "discount"

        await query.edit_message_text(
            "🎟 İNDİRİM KODU\n\n"
            "İndirim kodunu mesaj olarak gönder.\n"
            "Vazgeçmek için /start yaz."
        )
        return

    if data == "payment":
        await query.edit_message_text(
            "💳 ÖDEME EKRANI\n\n"
            "Bu bölüm şu anda demo modundadır.\n"
            "Gerçek ödeme alınmaz.\n"
            "Kart numarası, CVV veya banka şifresi göndermeyin.",
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "Demo işlemini tamamla",
                        callback_data="finish_demo",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "İptal",
                        callback_data="cancel",
                    )
                ],
            ]),
        )
        return

    if data == "finish_demo":
        sticker_id = os.environ.get(
            "DUCK_STICKER_FILE_ID",
            "",
        ).strip()

        context.user_data.clear()

        if sticker_id:
            try:
                await query.message.reply_sticker(
                    sticker=sticker_id
                )
            except Exception:
                logger.exception("Ördek çıkartması gönderilemedi.")
                await query.message.reply_text("🦆")

        else:
            await query.message.reply_text("🦆")

        await query.message.reply_text(
            "Your Card Delete\n\n"
            "Demo tamamlandı. Kart bilgisi alınmadı veya saklanmadı."
        )

        await query.edit_message_text(
            "Demo işlemi tamamlandı.\n"
            "Gerçek sipariş veya ödeme oluşturulmadı."
        )
        return

    if data == "cancel":
        context.user_data.clear()

        await query.edit_message_text(
            "İşlem iptal edildi. /start ile yeniden başlayabilirsin."
        )


async def text_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    stage = context.user_data.get("stage")
    message = update.effective_message
    text = (message.text or "").strip()

    if stage == "discount":
        code = text.upper()

        if code not in DISCOUNT_CODES:
            await message.reply_text(
                "❌ Geçersiz indirim kodu."
            )
            return

        if code in used_codes:
            await message.reply_text(
                "❌ Bu indirim kodu daha önce kullanılmış."
            )
            return

        context.user_data["discount_code"] = code
        context.user_data["discount_percent"] = 10
        used_codes.add(code)

        await message.reply_text(
            "✅ Demo indirim kodu kabul edildi.\n"
            "İndirim: %10\n\n"
            "Not: Bu demo sürümünde kod, giriş yapıldığı anda "
            "kullanılmış sayılır. Gerçek satışta kod ancak "
            "ödeme doğrulandıktan sonra tüketilmelidir."
        )

        context.user_data["stage"] = "player_id"

        await message.reply_text(
            "Şimdi PUBG Mobile oyuncu ID'ni gönder."
        )
        return

    if stage == "player_id":
        if not text.isdigit() or not 5 <= len(text) <= 20:
            await message.reply_text(
                "Lütfen yalnızca 5-20 rakamdan oluşan PUBG ID gönder."
            )
            return

        package = context.user_data.get("package")

        if package not in PACKAGES:
            context.user_data.clear()
            await message.reply_text(
                "Oturum bulunamadı. /start ile yeniden başla."
            )
            return

        context.user_data["player_id"] = text
        context.user_data["stage"] = "payment"

        discount = context.user_data.get(
            "discount_percent",
            0,
        )

        await message.reply_text(
            "📋 SİPARİŞ ÖZETİ\n\n"
            f"UC paketi: {PACKAGES[package]}\n"
            f"PUBG ID: {text}\n"
            f"Demo indirim: %{discount}\n\n"
            "Devam etmek için demo ödeme ekranını aç.",
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "Ödeme ekranına git",
                        callback_data="payment",
                    )
                ]
            ]),
        )
        return

    await message.reply_text(
        "Başlamak için /start yaz."
    )


async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE,
):
    logger.error(
        "Bot hatası:",
        exc_info=context.error,
    )


def main():
    token = os.environ.get("BOT_TOKEN", "").strip()
    render_url = os.environ.get(
        "RENDER_EXTERNAL_URL",
        "",
    ).strip().rstrip("/")

    port = int(os.environ.get("PORT", "10000"))

    if not token:
        raise RuntimeError("BOT_TOKEN ayarlanmamış.")

    if not render_url.startswith("https://"):
        raise RuntimeError(
            "RENDER_EXTERNAL_URL bulunamadı veya HTTPS değil."
        )

    webhook_path = "habib-telegram-webhook"
    webhook_url = f"{render_url}/{webhook_path}"

    application = (
        Application.builder()
        .token(token)
        .build()
    )

    application.add_handler(
        CommandHandler("start", start)
    )
    application.add_handler(
        CommandHandler("cancel", cancel)
    )
    application.add_handler(
        CallbackQueryHandler(callback_handler)
    )
    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            text_handler,
        )
    )
    application.add_error_handler(error_handler)

    logger.info("HABIB UC BOT webhook başlatılıyor.")

    application.run_webhook(
        listen="0.0.0.0",
        port=port,
        url_path=webhook_path,
        webhook_url=webhook_url,
        secret_token=secrets.token_urlsafe(32),
        drop_pending_updates=False,
        bootstrap_retries=5,
    )


if __name__ == "__main__":
    main()
