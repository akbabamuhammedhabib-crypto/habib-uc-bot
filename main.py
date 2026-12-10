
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

# ==========================================
# YÖNETİCİ AYARLARI
# ==========================================

ADMIN_IDS = {
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "8584344458").split(",")
    if x.strip().isdigit()
}

# ==========================================
# UC PAKETLERİ VE ABD FİYATLARI
# ==========================================

PACKAGES = {
    "30": "30 UC",
    "60": "60 UC",
    "325": "325 UC",
    "660": "660 UC",
    "1800": "1800 UC",
    "3850": "3850 UC",
    "8100": "8100 UC",
}

PRICES = {
    "30": 0.49,
    "60": 0.99,
    "325": 4.99,
    "660": 9.99,
    "1800": 24.99,
    "3850": 49.99,
    "8100": 99.99,
}

LANGUAGES = {
    "en": "🇺🇸 English",
    "ar": "🇸🇦 العربية",
    "tr": "🇹🇷 Türkçe",
    "ku": "☀️ Kurdî",
}

# ==========================================
# ÇEVİRİLER
# ==========================================

TEXTS = {
    "en": {
        "welcome": "🐤 HABIB UC BOT\n\nWelcome!\nPlease choose a UC package.\n\nThis version is currently in DEMO mode.",
        "choose_language": "🌍 Choose your language:",
        "packages": "Please choose a UC package:",
        "player_id": "Please send your PUBG Mobile Player ID.\nTo cancel, use /cancel.",
        "invalid_id": "Please send a Player ID containing 5-20 digits.",
        "no_session": "Session not found. Please use /start.",
        "order": "📋 ORDER SUMMARY\n\nPackage: {package}\nPrice: ${price}\nPUBG ID: {player_id}\nDiscount: 0%\n\nContinue to the demo payment screen.",
        "payment": "💳 PAYMENT SCREEN\n\nThis bot is currently in DEMO mode.\nNo real payments are accepted.\nDo not send card numbers, CVV codes or banking passwords.",
        "finish": "Complete demo",
        "cancel": "Cancel",
        "cancelled": "Operation cancelled. Use /start to begin again.",
        "demo_done": "Demo completed. No real order or payment was created.",
        "card_notice": "Card information was not collected or stored.",
        "sticker_error": "The duck sticker could not be sent.",
        "start_again": "Use /start to begin.",
        "terms_title": "📜 HABIB UC – TERMS & CONDITIONS",
        "terms_intro": "Please read the terms before continuing.",
        "view_terms": "📄 View Terms & Conditions",
        "agree": "☐ I agree to the Terms & Conditions",
        "agreed": "☑ I agree to the Terms & Conditions",
        "continue": "Continue",
        "terms": "📜 TERMS & CONDITIONS\n\n1. Correct PUBG Player ID\nCustomers are responsible for providing the correct PUBG Mobile Player ID.\n\n2. UC Delivery\nDelivery is not available in this demo version. In a future service, orders will only be processed after payment verification.\n\n3. Refund Policy\nRefund requests should be submitted within 7 days of successful UC delivery. If any UC from the purchased package has been spent, a refund may not be available, subject to applicable consumer protection laws.\n\n4. Payment Policy\nNever share your card number, CVV, banking password or verification codes.\n\n5. Consumer Rights\nNothing in these terms removes mandatory consumer rights under applicable law.\n\nNOTICE: HABIB UC is currently in DEMO mode. No real payments or UC top-ups are available.",
        "terms_required": "Please read and accept the Terms & Conditions before continuing.",
        "change_language": "🌍 Change language",
        "back": "⬅️ Back",
    },

    "tr": {
        "welcome": "🐤 HABIB UC BOT\n\nHoş geldin!\nLütfen bir UC paketi seç.\n\nBu sürüm şu anda DEMO modundadır.",
        "choose_language": "🌍 Dilini seç:",
        "packages": "Lütfen bir UC paketi seç:",
        "player_id": "Lütfen PUBG Mobile oyuncu ID'ni gönder.\nİptal etmek için /cancel yaz.",
        "invalid_id": "Lütfen 5-20 rakamdan oluşan bir PUBG ID gönder.",
        "no_session": "Oturum bulunamadı. Lütfen /start yaz.",
        "order": "📋 SİPARİŞ ÖZETİ\n\nPaket: {package}\nFiyat: ${price}\nPUBG ID: {player_id}\nİndirim: %0\n\nDemo ödeme ekranına geçebilirsin.",
        "payment": "💳 ÖDEME EKRANI\n\nBu bot şu anda DEMO modundadır.\nGerçek ödeme alınmaz.\nKart numarası, CVV veya banka şifresi gönderme.",
        "finish": "Demo işlemini tamamla",
        "cancel": "İptal",
        "cancelled": "İşlem iptal edildi. Yeniden başlamak için /start yaz.",
        "demo_done": "Demo tamamlandı. Gerçek sipariş veya ödeme oluşturulmadı.",
        "card_notice": "Kart bilgisi alınmadı veya saklanmadı.",
        "sticker_error": "Ördek sticker'ı gönderilemedi.",
        "start_again": "Başlamak için /start yaz.",
        "terms_title": "📜 HABIB UC – KULLANIM KOŞULLARI",
        "terms_intro": "Devam etmeden önce lütfen koşulları oku.",
        "view_terms": "📄 Sözleşmeyi görüntüle",
        "agree": "☐ Kullanım koşullarını kabul ediyorum",
        "agreed": "☑ Kullanım koşullarını kabul ediyorum",
        "continue": "Devam et",
        "terms": "📜 KULLANIM KOŞULLARI\n\n1. Doğru PUBG Oyuncu ID'si\nMüşteri doğru PUBG Mobile oyuncu ID'sini vermekten sorumludur.\n\n2. UC Teslimatı\nBu demo sürümünde teslimat yapılmamaktadır. Gelecekteki hizmette siparişler ödeme doğrulandıktan sonra işleme alınacaktır.\n\n3. İade Politikası\nİade talepleri başarılı UC teslimatından itibaren 7 gün içinde iletilmelidir. Satın alınan paketteki herhangi bir UC harcanmışsa, yürürlükteki tüketici koruma mevzuatına tabi olmak üzere iade mümkün olmayabilir.\n\n4. Ödeme Politikası\nKart numaranı, CVV kodunu, banka şifreni veya doğrulama kodlarını kimseyle paylaşma.\n\n5. Tüketici Hakları\nBu koşullar yürürlükteki mevzuattan doğan zorunlu tüketici haklarını ortadan kaldırmaz.\n\nUYARI: HABIB UC şu anda DEMO modundadır. Gerçek ödeme veya UC yüklemesi yapılmamaktadır.",
        "terms_required": "Devam etmeden önce lütfen sözleşmeyi oku ve kabul et.",
        "change_language": "🌍 Dil değiştir",
        "back": "⬅️ Geri",
    },

    "ar": {
        "welcome": "🐤 HABIB UC BOT\n\nمرحباً بك!\nيرجى اختيار باقة UC.\n\nهذا الإصدار في الوضع التجريبي حالياً.",
        "choose_language": "🌍 اختر لغتك:",
        "packages": "يرجى اختيار باقة UC:",
        "player_id": "يرجى إرسال معرف لاعب PUBG Mobile.\nللإلغاء، أرسل /cancel.",
        "invalid_id": "يرجى إرسال معرف لاعب مكوّن من 5 إلى 20 رقماً.",
        "no_session": "لم يتم العثور على الجلسة. يرجى إرسال /start.",
        "order": "📋 ملخص الطلب\n\nالباقة: {package}\nالسعر: ${price}\nمعرف PUBG: {player_id}\nالخصم: 0%\n\nيمكنك المتابعة إلى شاشة الدفع التجريبية.",
        "payment": "💳 شاشة الدفع\n\nهذا البوت في الوضع التجريبي حالياً.\nلا يتم قبول أي مدفوعات حقيقية.\nلا ترسل رقم البطاقة أو رمز CVV أو كلمة مرور البنك.",
        "finish": "إنهاء العملية التجريبية",
        "cancel": "إلغاء",
        "cancelled": "تم إلغاء العملية. أرسل /start للبدء من جديد.",
        "demo_done": "اكتملت العملية التجريبية. لم يتم إنشاء طلب أو دفع حقيقي.",
        "card_notice": "لم يتم جمع معلومات البطاقة أو تخزينها.",
        "sticker_error": "تعذر إرسال ملصق البطة.",
        "start_again": "أرسل /start للبدء.",
        "terms_title": "📜 HABIB UC – الشروط والأحكام",
        "terms_intro": "يرجى قراءة الشروط قبل المتابعة.",
        "view_terms": "📄 عرض الشروط والأحكام",
        "agree": "☐ أوافق على الشروط والأحكام",
        "agreed": "☑ أوافق على الشروط والأحكام",
        "continue": "متابعة",
        "terms": "📜 الشروط والأحكام\n\n1. معرف PUBG الصحيح\nيتحمل العميل مسؤولية تقديم معرف PUBG Mobile الصحيح.\n\n2. تسليم UC\nلا تتوفر خدمة التسليم في هذا الإصدار التجريبي. في الخدمة المستقبلية، تتم معالجة الطلبات بعد التحقق من الدفع.\n\n3. سياسة الاسترداد\nيجب تقديم طلبات الاسترداد خلال 7 أيام من تسليم UC بنجاح. إذا تم إنفاق أي كمية من UC المشتراة، فقد لا يكون الاسترداد متاحاً، مع مراعاة قوانين حماية المستهلك المعمول بها.\n\n4. سياسة الدفع\nلا تشارك رقم بطاقتك أو رمز CVV أو كلمة مرور البنك أو رموز التحقق.\n\n5. حقوق المستهلك\nلا تلغي هذه الشروط أي حقوق إلزامية للمستهلك بموجب القانون.\n\nتنبيه: HABIB UC يعمل حالياً في الوضع التجريبي. لا تتوفر مدفوعات حقيقية أو شحن UC.",
        "terms_required": "يرجى قراءة الشروط والأحكام والموافقة عليها قبل المتابعة.",
        "change_language": "🌍 تغيير اللغة",
        "back": "⬅️ رجوع",
    },

    "ku": {
        "welcome": "🐤 HABIB UC BOT\n\nBi xêr hatî!\nJi kerema xwe pakêtek UC hilbijêre.\n\nEv guhertoya DEMO ye.",
        "choose_language": "🌍 Zimanê xwe hilbijêre:",
        "packages": "Ji kerema xwe pakêtek UC hilbijêre:",
        "player_id": "Ji kerema xwe nasnameya lîstikvanê PUBG Mobile bişîne.\nJi bo betalkirinê /cancel binivîse.",
        "invalid_id": "Ji kerema xwe nasnameyek bi 5 heta 20 hejmaran bişîne.",
        "no_session": "Danûstandin nehat dîtin. Ji kerema xwe /start binivîse.",
        "order": "📋 KURTEYA SIPARÎŞÊ\n\nPakêt: {package}\nBihayê: ${price}\nNasnameya PUBG: {player_id}\nDaxistin: 0%\n\nTu dikarî derbasî ekranê dayîna demo bibî.",
        "payment": "💳 EKRANA DAYÎNÊ\n\nEv bot niha di moda DEMO de ye.\nPereyên rastîn nayên wergirtin.\nHejmara kartê, CVV an şîfreya bankê nenêre.",
        "finish": "Qedandina demo",
        "cancel": "Betal bike",
        "cancelled": "Kar hat betal kirin. Ji bo destpêkirina nû /start binivîse.",
        "demo_done": "Demo qediya. Siparîş an dayîna rastîn nehate çêkirin.",
        "card_notice": "Agahiyên kartê nehatin wergirtin an tomarkirin.",
        "sticker_error": "Şiklê ordekê nehat şandin.",
        "start_again": "Ji bo destpêkirinê /start binivîse.",
        "terms_title": "📜 HABIB UC – MERC Û ŞERT",
        "terms_intro": "Ji kerema xwe berî domandinê mercan bixwîne.",
        "view_terms": "📄 Merc û şertan bibîne",
        "agree": "☐ Ez merc û şertan qebûl dikim",
        "agreed": "☑ Ez merc û şertan qebûl dikim",
        "continue": "Berdewam bike",
        "terms": "📜 MERC Û ŞERT\n\n1. Nasnameya rast a PUBG\nKiriyar berpirsiyar e ku nasnameya rast a PUBG Mobile bide.\n\n2. Radestkirina UC\nDi vê guhertoya demo de radestkirin tune ye. Di servîsa pêşerojê de, siparîş piştî piştrastkirina dayînê têne pêvajokirin.\n\n3. Polîtîkaya vegerandinê\nDaxwazên vegerandinê divê di nav 7 rojan de piştî radestkirina serkeftî ya UC bêne şandin. Heke ji pakêta kirî her mîqdarek UC were xerc kirin, dibe ku vegerandin ne gengaz be, li gorî qanûnên parastina xerîdar ên derbasdar.\n\n4. Polîtîkaya dayînê\nHejmara karta xwe, CVV, şîfreya bankê an kodên piştrastkirinê bi kesî re parve neke.\n\n5. Mafên xerîdar\nEv merc mafên mecbûrî yên xerîdar ên di qanûnên derbasdar de tune nake.\n\nAGAHÎ: HABIB UC niha di moda DEMO de ye. Dayînên rastîn an barkirina UC tune ye.",
        "terms_required": "Ji kerema xwe berî domandinê mercan bixwîne û qebûl bike.",
        "change_language": "🌍 Ziman biguherîne",
        "back": "⬅️ Vegere",
    },
}


def tr(context, key, **kwargs):
    lang = context.user_data.get("lang", "en")
    template = TEXTS.get(lang, TEXTS["en"]).get(
        key, TEXTS["en"].get(key, key)
    )
    return template.format(**kwargs)


# ==========================================
# KLAVYELER
# ==========================================

def language_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🇺🇸 English", callback_data="language:en"),
            InlineKeyboardButton("🇸🇦 العربية", callback_data="language:ar"),
        ],
        [
            InlineKeyboardButton("🇹🇷 Türkçe", callback_data="language:tr"),
            InlineKeyboardButton("☀️ Kurdî", callback_data="language:ku"),
        ],
    ])


def main_keyboard(context):
    rows = []
    package_items = list(PACKAGES.items())

    for i in range(0, len(package_items), 2):
        row = []

        for amount, label in package_items[i:i + 2]:
            price = PRICES[amount]

            row.append(
                InlineKeyboardButton(
                    f"{label} — ${price:.2f}",
                    callback_data=f"package:{amount}",
                )
            )

        rows.append(row)

    rows.append([
        InlineKeyboardButton(
            tr(context, "change_language"),
            callback_data="change_language",
        )
    ])

    rows.append([
        InlineKeyboardButton(
            tr(context, "cancel"),
            callback_data="cancel",
        )
    ])

    return InlineKeyboardMarkup(rows)


def terms_keyboard(context):
    accepted = context.user_data.get("terms_accepted", False)

    rows = [
        [
            InlineKeyboardButton(
                tr(context, "view_terms"),
                callback_data="terms_view",
            )
        ],
        [
            InlineKeyboardButton(
                tr(context, "agreed" if accepted else "agree"),
                callback_data="terms_accept",
            )
        ],
    ]

    if accepted:
        rows.append([
            InlineKeyboardButton(
                tr(context, "continue"),
                callback_data="terms_continue",
            )
        ])

    rows.append([
        InlineKeyboardButton(
            tr(context, "cancel"),
            callback_data="cancel",
        )
    ])

    return InlineKeyboardMarkup(rows)


# ==========================================
# YÖNETİCİ PANELİ
# ==========================================

def admin_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📦 Siparişler",
                callback_data="admin:orders",
            ),
            InlineKeyboardButton(
                "👥 Müşteriler",
                callback_data="admin:customers",
            ),
        ],
        [
            InlineKeyboardButton(
                "🎟 İndirim Kodları",
                callback_data="admin:coupons",
            ),
            InlineKeyboardButton(
                "📊 İstatistikler",
                callback_data="admin:stats",
            ),
        ],
        [
            InlineKeyboardButton(
                "💬 Destek Mesajları",
                callback_data="admin:support",
            ),
        ],
    ])


async def admin_panel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    user = update.effective_user
    message = update.effective_message

    if not user or user.id not in ADMIN_IDS:
        await message.reply_text(
            "⛔ Bu alana erişim yetkiniz yok."
        )
        logger.warning("Yetkisiz yönetici giriş denemesi.")
        return

    username = (
        f"@{user.username}"
        if user.username
        else "Kullanıcı adı yok"
    )

    await message.reply_text(
        "🐤 HABIB UC\n"
        "━━━━━━━━━━━━━━━━\n"
        "🛠 YÖNETİCİ PANELİ\n\n"
        "✅ Yönetici doğrulandı.\n\n"
        f"👤 Yönetici: {user.full_name}\n"
        f"🔹 Kullanıcı adı: {username}\n"
        f"🆔 Telegram ID: {user.id}\n\n"
        "🔐 Yetki: YÖNETİCİ\n\n"
        "Aşağıdaki yönetim bölümünü seç:",
        reply_markup=admin_keyboard(),
    )


# ==========================================
# SÖZLEŞME
# ==========================================

async def show_terms(update, context):
    query = update.callback_query

    await query.edit_message_text(
        tr(context, "terms"),
        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    tr(context, "back"),
                    callback_data="terms_back",
                )
            ]
        ]),
    )


# ==========================================
# KOMUTLAR
# ==========================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    context.user_data.clear()
    context.user_data["lang"] = "en"

    await update.effective_message.reply_text(
        tr(context, "choose_language"),
        reply_markup=language_keyboard(),
    )


async def cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    lang = context.user_data.get("lang", "en")

    context.user_data.clear()
    context.user_data["lang"] = lang

    await update.effective_message.reply_text(
        tr(context, "cancelled")
    )


# ==========================================
# BUTON İŞLEMLERİ
# ==========================================

async def callback_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query
    await query.answer()

    data = query.data or ""

    # YÖNETİCİ ANA MENÜSÜ
    if data == "admin:home":
        if query.from_user.id not in ADMIN_IDS:
            await query.answer(
                "⛔ Yetkiniz yok.",
                show_alert=True,
            )
            return

        await query.edit_message_text(
            "🐤 HABIB UC\n"
            "🛠 YÖNETİCİ PANELİ\n\n"
            "Yönetim bölümünü seç:",
            reply_markup=admin_keyboard(),
        )
        return

    # YÖNETİCİ BÖLÜMLERİ
    if data.startswith("admin:"):
        if query.from_user.id not in ADMIN_IDS:
            await query.answer(
                "⛔ Yetkiniz yok.",
                show_alert=True,
            )
            return

        section = data.split(":", 1)[1]

        section_names = {
            "orders": "📦 Siparişler",
            "customers": "👥 Müşteriler",
            "coupons": "🎟 İndirim Kodları",
            "stats": "📊 İstatistikler",
            "support": "💬 Destek Mesajları",
        }

        await query.edit_message_text(
            "🛠 YÖNETİCİ PANELİ\n\n"
            f"{section_names.get(section, 'Bölüm')}\n\n"
            "Bu bölümün işlevleri sonraki aşamada eklenecek.",
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "⬅️ Yönetici Paneline Dön",
                        callback_data="admin:home",
                    )
                ]
            ]),
        )
        return

    # DİL SEÇİMİ
    if data.startswith("language:"):
        lang = data.split(":", 1)[1]

        if lang not in TEXTS:
            return

        context.user_data.clear()
        context.user_data["lang"] = lang

        await query.edit_message_text(
            tr(context, "welcome"),
            reply_markup=main_keyboard(context),
        )
        return

    # DİL DEĞİŞTİRME
    if data == "change_language":
        await query.edit_message_text(
            tr(context, "choose_language"),
            reply_markup=language_keyboard(),
        )
        return

    # PAKET SEÇİMİ
    if data.startswith("package:"):
        amount = data.split(":", 1)[1]

        if amount not in PACKAGES:
            await query.edit_message_text(
                tr(context, "no_session")
            )
            return

        context.user_data["package"] = amount
        context.user_data["terms_accepted"] = False
        context.user_data["stage"] = "terms"

        await query.edit_message_text(
            f"{tr(context, 'terms_title')}\n\n"
            f"{PACKAGES[amount]}\n"
            f"${PRICES[amount]:.2f}\n\n"
            f"{tr(context, 'terms_intro')}",
            reply_markup=terms_keyboard(context),
        )
        return

    # SÖZLEŞMEYİ GÖRÜNTÜLE
    if data == "terms_view":
        await show_terms(update, context)
        return

    # SÖZLEŞMEYE GERİ DÖN
    if data == "terms_back":
        package = context.user_data.get("package", "")

        await query.edit_message_text(
            f"{tr(context, 'terms_title')}\n\n"
            f"{PACKAGES.get(package, '')}\n"
            f"${PRICES.get(package, 0):.2f}\n\n"
            f"{tr(context, 'terms_intro')}",
            reply_markup=terms_keyboard(context),
        )
        return

    # SÖZLEŞME KABULÜ
    if data == "terms_accept":
        context.user_data["terms_accepted"] = not (
            context.user_data.get("terms_accepted", False)
        )

        package = context.user_data.get("package", "")

        await query.edit_message_text(
            f"{tr(context, 'terms_title')}\n\n"
            f"{PACKAGES.get(package, '')}\n"
            f"${PRICES.get(package, 0):.2f}\n\n"
            f"{tr(context, 'terms_intro')}",
            reply_markup=terms_keyboard(context),
        )
        return

    # SÖZLEŞME SONRASI DEVAM
    if data == "terms_continue":
        if not context.user_data.get("terms_accepted"):
            await query.answer(
                tr(context, "terms_required"),
                show_alert=True,
            )
            return

        context.user_data["stage"] = "player_id"

        await query.edit_message_text(
            tr(context, "player_id")
        )
        return

    # DEMO ÖDEME EKRANI
    if data == "payment":
        await query.edit_message_text(
            tr(context, "payment"),
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        tr(context, "finish"),
                        callback_data="finish_demo",
                    )
                ],
                [
                    InlineKeyboardButton(
                        tr(context, "cancel"),
                        callback_data="cancel",
                    )
                ],
            ]),
        )
        return

    # DEMO TAMAMLAMA
    if data == "finish_demo":
        lang = context.user_data.get("lang", "en")

        context.user_data.clear()
        context.user_data["lang"] = lang

        try:
            await query.message.reply_sticker(
                sticker="CAACAgIAAxkBAAFZDsxrGpcejaF0h-q3doI9unRSTR7siQACSQIAAladvQoqlwydCFMhDj0E"
            )
        except Exception:
            logger.exception("Duck sticker could not be sent.")

            await query.message.reply_text(
                tr(context, "sticker_error")
            )

        await query.message.reply_text(
            tr(context, "card_notice")
        )

        await query.edit_message_text(
            tr(context, "demo_done")
        )
        return

    # İPTAL
    if data == "cancel":
        lang = context.user_data.get("lang", "en")

        context.user_data.clear()
        context.user_data["lang"] = lang

        await query.edit_message_text(
            tr(context, "cancelled")
        )
        return


# ==========================================
# MESAJ İŞLEMLERİ
# ==========================================

async def text_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    stage = context.user_data.get("stage")
    message = update.effective_message
    text = (message.text or "").strip()

    # PUBG PLAYER ID
    if stage == "player_id":
        if not text.isdigit() or not 5 <= len(text) <= 20:
            await message.reply_text(
                tr(context, "invalid_id")
            )
            return

        package = context.user_data.get("package")

        if package not in PACKAGES:
            context.user_data.clear()

            await message.reply_text(
                tr(context, "no_session")
            )
            return

        context.user_data["player_id"] = text
        context.user_data["stage"] = "payment"

        price = PRICES[package]

        await message.reply_text(
            tr(
                context,
                "order",
                package=PACKAGES[package],
                player_id=text,
                price=f"{price:.2f}",
            ),
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        tr(context, "payment"),
                        callback_data="payment",
                    )
                ]
            ]),
        )
        return

    await message.reply_text(
        tr(context, "start_again")
    )


# ==========================================
# HATA YÖNETİMİ
# ==========================================

async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE,
):
    logger.error(
        "Bot error:",
        exc_info=context.error,
    )


# ==========================================
# BOTU BAŞLAT
# ==========================================

def main():
    token = os.environ.get("BOT_TOKEN", "").strip()

    render_url = os.environ.get(
        "RENDER_EXTERNAL_URL",
        "",
    ).strip().rstrip("/")

    port = int(os.environ.get("PORT", "10000"))

    if not token:
        raise RuntimeError(
            "BOT_TOKEN is not configured."
        )

    if not render_url.startswith("https://"):
        raise RuntimeError(
            "RENDER_EXTERNAL_URL is missing or is not HTTPS."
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
        CommandHandler("admin8584344458", admin_panel)
    )

    application.add_handler(
        CommandHandler("admin", admin_panel)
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

    application.add_error_handler(
        error_handler
    )

    logger.info("HABIB UC BOT webhook starting.")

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
