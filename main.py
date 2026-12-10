
import logging
import os
import secrets
import sqlite3
from datetime import datetime, timezone

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# =====================================================
# AYARLAR
# =====================================================

ADMIN_IDS = {
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "8584344458").split(",")
    if x.strip().isdigit()
}

DATABASE_PATH = os.getenv("DATABASE_PATH", "habib_uc.sqlite3")

PACKAGES = {
    "30": "30 UC",
    "60": "60 UC",
    "325": "325 UC",
    "660": "660 UC",
    "1800": "1800 UC",
    "3850": "3850 UC",
    "8100": "8100 UC",
}

DEFAULT_PRICES = {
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

TEXTS = {
    "en": {
        "choose_language": "🌍 Choose your language:",
        "welcome": "🐤 HABIB UC BOT\n\nWelcome! Please choose a UC package.\n\nDEMO MODE: No real payments or UC delivery.",
        "packages": "Please choose a UC package:",
        "player_id": "Send your PUBG Mobile Player ID (5-20 digits).\nUse /cancel to cancel.",
        "invalid_id": "Please send a Player ID containing 5-20 digits.",
        "order": "📋 ORDER SUMMARY\n\nPackage: {package}\nPrice: ${price}\nPUBG ID: {player_id}\nDiscount: 0%\n\nContinue to the demo payment screen.",
        "payment": "💳 DEMO PAYMENT SCREEN\n\nNo real payments are accepted. Do not send card numbers, CVV codes or banking passwords.",
        "finish": "Complete demo",
        "cancel": "Cancel",
        "cancelled": "Operation cancelled. Use /start to begin again.",
        "demo_done": "Demo completed. No real payment or UC delivery took place. Demo order #{order_id} was recorded.",
        "card_notice": "Card information was not collected or stored.",
        "terms_title": "📜 HABIB UC – TERMS & CONDITIONS",
        "terms_intro": "Please read the terms before continuing.",
        "view_terms": "📄 View Terms & Conditions",
        "agree": "☐ I agree to the Terms & Conditions",
        "agreed": "☑ I agree to the Terms & Conditions",
        "continue": "Continue",
        "terms": "📜 TERMS & CONDITIONS\n\n1. Correct PUBG Player ID: Customers are responsible for providing the correct Player ID.\n\n2. UC Delivery: Delivery is unavailable in this demo version.\n\n3. Refunds: Applicable consumer protection laws remain in force.\n\n4. Payment safety: Never share card numbers, CVV, banking passwords or verification codes.\n\nNOTICE: HABIB UC is currently in DEMO mode. No real payments or UC top-ups are available.",
        "terms_required": "Please accept the Terms & Conditions first.",
        "change_language": "🌍 Change language",
        "back": "⬅️ Back",
        "my_orders": "📜 My orders",
        "support": "💬 Support",
        "support_prompt": "Send your support message. Do not include card details, passwords or verification codes.",
        "support_sent": "Your support message was received. Ticket #{ticket_id}.",
        "no_orders": "You have no recorded orders yet.",
        "maintenance": "The bot is temporarily under maintenance. Please try again later.",
        "start_again": "Use /start to begin.",
        "sticker_error": "The duck sticker could not be sent.",
    },
    "tr": {
        "choose_language": "🌍 Dilini seç:",
        "welcome": "🐤 HABIB UC BOT\n\nHoş geldin! Lütfen bir UC paketi seç.\n\nDEMO MODU: Gerçek ödeme veya UC teslimatı yapılmaz.",
        "packages": "Lütfen bir UC paketi seç:",
        "player_id": "PUBG Mobile oyuncu ID'ni gönder (5-20 rakam).\nİptal için /cancel yaz.",
        "invalid_id": "Lütfen 5-20 rakamdan oluşan bir PUBG ID gönder.",
        "order": "📋 SİPARİŞ ÖZETİ\n\nPaket: {package}\nFiyat: ${price}\nPUBG ID: {player_id}\nİndirim: %0\n\nDemo ödeme ekranına geçebilirsin.",
        "payment": "💳 DEMO ÖDEME EKRANI\n\nGerçek ödeme alınmaz. Kart numarası, CVV, banka şifresi veya doğrulama kodu gönderme.",
        "finish": "Demo işlemini tamamla",
        "cancel": "İptal",
        "cancelled": "İşlem iptal edildi. Yeniden başlamak için /start yaz.",
        "demo_done": "Demo tamamlandı. Gerçek ödeme veya UC teslimatı yapılmadı. Demo siparişi #{order_id} kaydedildi.",
        "card_notice": "Kart bilgisi alınmadı veya saklanmadı.",
        "terms_title": "📜 HABIB UC – KULLANIM KOŞULLARI",
        "terms_intro": "Devam etmeden önce lütfen koşulları oku.",
        "view_terms": "📄 Sözleşmeyi görüntüle",
        "agree": "☐ Kullanım koşullarını kabul ediyorum",
        "agreed": "☑ Kullanım koşullarını kabul ediyorum",
        "continue": "Devam et",
        "terms": "📜 KULLANIM KOŞULLARI\n\n1. Doğru PUBG ID: Müşteri doğru oyuncu ID'sini vermekten sorumludur.\n\n2. UC Teslimatı: Bu demo sürümünde teslimat yapılmaz.\n\n3. İade: Yürürlükteki tüketici koruma mevzuatı geçerlidir.\n\n4. Güvenlik: Kart numaranı, CVV kodunu, banka şifreni veya doğrulama kodlarını paylaşma.\n\nUYARI: HABIB UC DEMO modundadır. Gerçek ödeme veya UC yüklemesi yapılmaz.",
        "terms_required": "Devam etmeden önce sözleşmeyi kabul et.",
        "change_language": "🌍 Dil değiştir",
        "back": "⬅️ Geri",
        "my_orders": "📜 Siparişlerim",
        "support": "💬 Destek",
        "support_prompt": "Destek mesajını gönder. Kart bilgisi, şifre veya doğrulama kodu gönderme.",
        "support_sent": "Destek mesajın alındı. Talep numaran: #{ticket_id}.",
        "no_orders": "Henüz kayıtlı siparişin yok.",
        "maintenance": "Bot geçici olarak bakımda. Lütfen daha sonra tekrar dene.",
        "start_again": "Başlamak için /start yaz.",
        "sticker_error": "Ördek sticker'ı gönderilemedi.",
    },
    "ar": {
        "choose_language": "🌍 اختر لغتك:",
        "welcome": "🐤 HABIB UC BOT\n\nمرحباً بك! يرجى اختيار باقة UC.\n\nالوضع التجريبي: لا توجد مدفوعات حقيقية أو تسليم UC.",
        "packages": "يرجى اختيار باقة UC:",
        "player_id": "أرسل معرف لاعب PUBG Mobile (من 5 إلى 20 رقماً).\nللإلغاء أرسل /cancel.",
        "invalid_id": "يرجى إرسال معرف مكوّن من 5 إلى 20 رقماً.",
        "order": "📋 ملخص الطلب\n\nالباقة: {package}\nالسعر: ${price}\nمعرف PUBG: {player_id}\nالخصم: 0%\n\nيمكنك المتابعة إلى شاشة الدفع التجريبية.",
        "payment": "💳 شاشة دفع تجريبية\n\nلا نقبل مدفوعات حقيقية. لا ترسل بيانات البطاقة أو CVV أو كلمة مرور البنك.",
        "finish": "إنهاء العملية التجريبية",
        "cancel": "إلغاء",
        "cancelled": "تم إلغاء العملية. أرسل /start للبدء من جديد.",
        "demo_done": "اكتملت العملية التجريبية. لم يحدث دفع أو تسليم UC حقيقي. تم تسجيل الطلب التجريبي رقم #{order_id}.",
        "card_notice": "لم يتم جمع معلومات البطاقة أو تخزينها.",
        "terms_title": "📜 HABIB UC – الشروط والأحكام",
        "terms_intro": "يرجى قراءة الشروط قبل المتابعة.",
        "view_terms": "📄 عرض الشروط والأحكام",
        "agree": "☐ أوافق على الشروط والأحكام",
        "agreed": "☑ أوافق على الشروط والأحكام",
        "continue": "متابعة",
        "terms": "📜 الشروط والأحكام\n\n1. معرف PUBG الصحيح: العميل مسؤول عن تقديم المعرف الصحيح.\n\n2. تسليم UC: التسليم غير متاح في النسخة التجريبية.\n\n3. الاسترداد: تسري قوانين حماية المستهلك المعمول بها.\n\n4. الأمان: لا تشارك بيانات البطاقة أو CVV أو كلمات المرور أو رموز التحقق.\n\nتنبيه: HABIB UC في الوضع التجريبي ولا توجد مدفوعات أو شحن UC حقيقي.",
        "terms_required": "يرجى الموافقة على الشروط أولاً.",
        "change_language": "🌍 تغيير اللغة",
        "back": "⬅️ رجوع",
        "my_orders": "📜 طلباتي",
        "support": "💬 الدعم",
        "support_prompt": "أرسل رسالة الدعم. لا ترسل بيانات البطاقة أو كلمات المرور أو رموز التحقق.",
        "support_sent": "تم استلام رسالتك. رقم التذكرة #{ticket_id}.",
        "no_orders": "ليس لديك طلبات مسجلة حتى الآن.",
        "maintenance": "البوت تحت الصيانة مؤقتاً. يرجى المحاولة لاحقاً.",
        "start_again": "أرسل /start للبدء.",
        "sticker_error": "تعذر إرسال ملصق البطة.",
    },
    "ku": {
        "choose_language": "🌍 Zimanê xwe hilbijêre:",
        "welcome": "🐤 HABIB UC BOT\n\nBi xêr hatî! Ji kerema xwe pakêtek UC hilbijêre.\n\nMODA DEMO: Dayîna rastîn an radestkirina UC tune ye.",
        "packages": "Ji kerema xwe pakêtek UC hilbijêre:",
        "player_id": "Nasnameya PUBG Mobile bişîne (5-20 hejmar).\nJi bo betalkirinê /cancel binivîse.",
        "invalid_id": "Ji kerema xwe nasnameyek bi 5 heta 20 hejmaran bişîne.",
        "order": "📋 KURTEYA SIPARÎŞÊ\n\nPakêt: {package}\nBihayê: ${price}\nNasnameya PUBG: {player_id}\nDaxistin: 0%\n\nTu dikarî derbasî ekrana demo bibî.",
        "payment": "💳 EKRANA DEMO\n\nPereyên rastîn nayên wergirtin. Agahiyên kartê an şîfreyên bankê nenêre.",
        "finish": "Qedandina demo",
        "cancel": "Betal bike",
        "cancelled": "Kar hat betal kirin. Ji bo destpêkirina nû /start binivîse.",
        "demo_done": "Demo qediya. Dayîn an radestkirina UC ya rastîn pêk nehat. Siparîşa demo #{order_id} hate tomar kirin.",
        "card_notice": "Agahiyên kartê nehatin wergirtin an tomar kirin.",
        "terms_title": "📜 HABIB UC – MERC Û ŞERT",
        "terms_intro": "Ji kerema xwe berî domandinê mercan bixwîne.",
        "view_terms": "📄 Merc û şertan bibîne",
        "agree": "☐ Ez merc û şertan qebûl dikim",
        "agreed": "☑ Ez merc û şertan qebûl dikim",
        "continue": "Berdewam bike",
        "terms": "📜 MERC Û ŞERT\n\n1. Nasnameya rast a PUBG: Kiriyar berpirsiyar e ku nasnameya rast bide.\n\n2. Radestkirina UC: Di vê guhertoya demo de radestkirin tune ye.\n\n3. Vegerandin: Qanûnên parastina xerîdar ên derbasdar tên sepandin.\n\n4. Ewlehî: Agahiyên kartê, CVV, şîfre an kodên piştrastkirinê parve neke.\n\nAGAHÎ: HABIB UC di moda DEMO de ye. Dayîn an barkirina UC ya rastîn tune ye.",
        "terms_required": "Ji kerema xwe pêşî mercan qebûl bike.",
        "change_language": "🌍 Ziman biguherîne",
        "back": "⬅️ Vegere",
        "my_orders": "📜 Siparîşên min",
        "support": "💬 Piştgirî",
        "support_prompt": "Peyama xwe bişîne. Agahiyên kartê, şîfre an kodên piştrastkirinê nenêre.",
        "support_sent": "Peyama te hat wergirtin. Hejmara daxwazê: #{ticket_id}.",
        "no_orders": "Hêj tu siparîşên te yên tomarkirî tune ne.",
        "maintenance": "Bot demkî di bin çêkirinê de ye. Paşê dîsa biceribîne.",
        "start_again": "Ji bo destpêkirinê /start binivîse.",
        "sticker_error": "Şiklê ordekê nehat şandin.",
    },
}


def tr(context, key, **kwargs):
    lang = context.user_data.get("lang", "en")
    template = TEXTS.get(lang, TEXTS["en"]).get(
        key, TEXTS["en"].get(key, key)
    )
    return template.format(**kwargs)


# =====================================================
# VERİTABANI
# =====================================================

def db():
    return sqlite3.connect(DATABASE_PATH, timeout=20)


def init_db():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS users (
                telegram_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                first_seen TEXT
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT,
                player_id TEXT,
                package TEXT,
                uc_amount INTEGER,
                price REAL,
                status TEXT,
                created_at TEXT
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS support (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                username TEXT,
                message TEXT,
                status TEXT DEFAULT 'open',
                created_at TEXT
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS coupons (
                code TEXT PRIMARY KEY,
                percent INTEGER,
                active INTEGER DEFAULT 0,
                created_at TEXT
            )
        """)
        con.execute(
            "INSERT OR IGNORE INTO settings(key, value) VALUES('maintenance', '0')"
        )
        for package, price in DEFAULT_PRICES.items():
            con.execute(
                "INSERT OR IGNORE INTO settings(key, value) VALUES(?, ?)",
                (f"price_{package}", str(price)),
            )


def get_setting(key, default=""):
    with db() as con:
        row = con.execute(
            "SELECT value FROM settings WHERE key=?", (key,)
        ).fetchone()
    return row[0] if row else default


def set_setting(key, value):
    with db() as con:
        con.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )


def get_price(package):
    try:
        return float(get_setting(f"price_{package}", DEFAULT_PRICES[package]))
    except (ValueError, KeyError):
        return DEFAULT_PRICES.get(package, 0.0)


def register_user(user):
    with db() as con:
        con.execute("""
            INSERT INTO users(telegram_id, username, full_name, first_seen)
            VALUES(?, ?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                username=excluded.username,
                full_name=excluded.full_name
        """, (
            user.id,
            user.username or "",
            user.full_name or "",
            datetime.now(timezone.utc).isoformat(),
        ))


def save_order(user, player_id, package):
    with db() as con:
        cur = con.execute("""
            INSERT INTO orders(
                telegram_id, username, full_name, player_id,
                package, uc_amount, price, status, created_at
            )
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user.id,
            user.username or "",
            user.full_name or "",
            player_id,
            package,
            int(package),
            get_price(package),
            "demo_completed",
            datetime.now(timezone.utc).isoformat(),
        ))
        return cur.lastrowid


def save_support(user, message):
    with db() as con:
        cur = con.execute("""
            INSERT INTO support(telegram_id, username, message, status, created_at)
            VALUES(?, ?, ?, 'open', ?)
        """, (
            user.id,
            user.username or "",
            message,
            datetime.now(timezone.utc).isoformat(),
        ))
        return cur.lastrowid


# =====================================================
# KLAVYELER
# =====================================================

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
    items = list(PACKAGES.items())

    for i in range(0, len(items), 2):
        row = []
        for amount, label in items[i:i + 2]:
            row.append(InlineKeyboardButton(
                f"{label} — ${get_price(amount):.2f}",
                callback_data=f"package:{amount}",
            ))
        rows.append(row)

    rows.extend([
        [
            InlineKeyboardButton(
                tr(context, "my_orders"), callback_data="orders:mine"
            ),
            InlineKeyboardButton(
                tr(context, "support"), callback_data="support:new"
            ),
        ],
        [
            InlineKeyboardButton(
                tr(context, "change_language"),
                callback_data="change_language",
            )
        ],
        [
            InlineKeyboardButton(
                tr(context, "cancel"), callback_data="cancel"
            )
        ],
    ])
    return InlineKeyboardMarkup(rows)


def terms_keyboard(context):
    accepted = context.user_data.get("terms_accepted", False)
    rows = [
        [InlineKeyboardButton(
            tr(context, "view_terms"), callback_data="terms_view"
        )],
        [InlineKeyboardButton(
            tr(context, "agreed" if accepted else "agree"),
            callback_data="terms_accept",
        )],
    ]
    if accepted:
        rows.append([InlineKeyboardButton(
            tr(context, "continue"), callback_data="terms_continue"
        )])
    rows.append([InlineKeyboardButton(
        tr(context, "cancel"), callback_data="cancel"
    )])
    return InlineKeyboardMarkup(rows)


def admin_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📦 Siparişler", callback_data="admin:orders"),
            InlineKeyboardButton("👥 Müşteriler", callback_data="admin:customers"),
        ],
        [
            InlineKeyboardButton("🎟 Kuponlar", callback_data="admin:coupons"),
            InlineKeyboardButton("📊 İstatistikler", callback_data="admin:stats"),
        ],
        [
            InlineKeyboardButton("💬 Destek", callback_data="admin:support"),
            InlineKeyboardButton("⚙️ Ayarlar", callback_data="admin:settings"),
        ],
    ])


def admin_back():
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("⬅️ Yönetici paneline dön", callback_data="admin:home")
    ]])


# =====================================================
# YÖNETİCİ KOMUTU
# =====================================================

async def admin_panel(update, context):
    user = update.effective_user
    if not user or user.id not in ADMIN_IDS:
        await update.effective_message.reply_text("⛔ Erişim yetkiniz yok.")
        return

    await update.effective_message.reply_text(
        "🐤 HABIB UC — YÖNETİCİ PANELİ\n\n"
        f"👤 {user.full_name}\n"
        f"🆔 {user.id}\n\n"
        "Yönetim bölümünü seç:",
        reply_markup=admin_keyboard(),
    )


async def show_admin_section(query, context, section):
    if section == "home":
        await query.edit_message_text(
            "🐤 HABIB UC — YÖNETİCİ PANELİ\n\nBölüm seç:",
            reply_markup=admin_keyboard(),
        )
        return

    if section == "orders":
        with db() as con:
            rows = con.execute("""
                SELECT id, full_name, username, telegram_id, player_id,
                       package, price, status, created_at
                FROM orders ORDER BY id DESC LIMIT 15
            """).fetchall()

        if not rows:
            body = "Henüz sipariş kaydı yok."
        else:
            lines = []
            for r in rows:
                lines.append(
                    f"#{r[0]} | {r[5]} UC | ${r[6]:.2f}\n"
                    f"👤 {r[1]} (@{r[2] or 'yok'})\n"
                    f"🆔 Telegram: {r[3]} | PUBG: {r[4]}\n"
                    f"Durum: {r[7]}\n"
                )
            body = "\n".join(lines)

        await query.edit_message_text(
            "📦 SON SİPARİŞLER\n\n" + body,
            reply_markup=admin_back(),
        )
        return

    if section == "customers":
        with db() as con:
            rows = con.execute("""
                SELECT u.telegram_id, u.full_name, u.username,
                       COUNT(o.id), COALESCE(SUM(o.price), 0)
                FROM users u
                LEFT JOIN orders o ON u.telegram_id=o.telegram_id
                GROUP BY u.telegram_id
                ORDER BY u.first_seen DESC LIMIT 20
            """).fetchall()

            top = con.execute("""
                SELECT u.full_name, u.username, COALESCE(SUM(o.price), 0)
                FROM users u JOIN orders o ON u.telegram_id=o.telegram_id
                GROUP BY u.telegram_id
                ORDER BY SUM(o.price) DESC LIMIT 5
            """).fetchall()

        lines = [
            f"🆔 {r[0]} | {r[1]} (@{r[2] or 'yok'})\n"
            f"Sipariş: {r[3]} | Demo toplamı: ${r[4]:.2f}"
            for r in rows
        ]
        top_lines = [
            f"{i}. {r[0]} (@{r[1] or 'yok'}) — ${r[2]:.2f}"
            for i, r in enumerate(top, 1)
        ]

        body = "\n\n".join(lines) if lines else "Henüz müşteri yok."
        top_body = "\n".join(top_lines) if top_lines else "Henüz veri yok."

        await query.edit_message_text(
            "👥 MÜŞTERİLER\n\n" + body +
            "\n\n🏆 EN ÇOK HARCAYAN İLK 5\n" + top_body +
            "\n\nNot: Tutarlar demo siparişlerinin görüntülenen değeridir; gerçek gelir değildir.",
            reply_markup=admin_back(),
        )
        return

    if section == "coupons":
        with db() as con:
            rows = con.execute(
                "SELECT code, percent, active FROM coupons ORDER BY created_at DESC LIMIT 20"
            ).fetchall()

        if rows:
            body = "\n".join(
                f"{r[0]} — %{r[1]} — {'Aktif' if r[2] else 'Pasif'}"
                for r in rows
            )
        else:
            body = "Henüz kupon kaydı yok."

        await query.edit_message_text(
            "🎟 KUPON YÖNETİMİ\n\n" + body +
            "\n\nMüşterilere uygulanan indirim şu anda %0. Kupon kullanımı kapalıdır.",
            reply_markup=admin_back(),
        )
        return

    if section == "stats":
        with db() as con:
            orders = con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            customers = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            uc = con.execute(
                "SELECT COALESCE(SUM(uc_amount), 0) FROM orders"
            ).fetchone()[0]
            total = con.execute(
                "SELECT COALESCE(SUM(price), 0) FROM orders"
            ).fetchone()[0]
            tickets = con.execute(
                "SELECT COUNT(*) FROM support WHERE status='open'"
            ).fetchone()[0]

        await query.edit_message_text(
            "📊 İSTATİSTİKLER\n\n"
            f"📦 Demo sipariş sayısı: {orders}\n"
            f"👥 Müşteri sayısı: {customers}\n"
            f"🪙 Demo UC toplamı: {uc:,}\n"
            f"💵 Demo sipariş toplam değeri: ${total:.2f}\n"
            f"💬 Açık destek talebi: {tickets}\n\n"
            "Not: Bunlar demo kayıtlarıdır; gerçek satış veya ciro değildir.",
            reply_markup=admin_back(),
        )
        return

    if section == "support":
        with db() as con:
            rows = con.execute("""
                SELECT id, telegram_id, username, message, created_at
                FROM support WHERE status='open'
                ORDER BY id DESC LIMIT 15
            """).fetchall()

        if not rows:
            await query.edit_message_text(
                "💬 Açık destek talebi yok.",
                reply_markup=admin_back(),
            )
            return

        lines = []
        buttons = []
        for r in rows:
            preview = r[3][:100].replace("\n", " ")
            lines.append(
                f"#{r[0]} | Telegram: {r[1]} | @{r[2] or 'yok'}\n{preview}"
            )
            buttons.append([InlineKeyboardButton(
                f"Talep #{r[0]} yanıtla",
                callback_data=f"admin:ticket:{r[0]}",
            )])

        buttons.append([InlineKeyboardButton(
            "⬅️ Yönetici paneline dön", callback_data="admin:home"
        )])

        await query.edit_message_text(
            "💬 AÇIK DESTEK TALEPLERİ\n\n" + "\n\n".join(lines),
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        return

    if section == "settings":
        maintenance = get_setting("maintenance", "0") == "1"
        status = "AÇIK" if maintenance else "KAPALI"

        buttons = [
            [InlineKeyboardButton("💲 Paket fiyatlarını değiştir", callback_data="admin:price")],
            [InlineKeyboardButton(
                f"🛠 Bakım modunu değiştir (şu an {status})",
                callback_data="admin:maintenance",
            )],
            [InlineKeyboardButton("📢 Duyuru gönder", callback_data="admin:broadcast")],
            [InlineKeyboardButton("⬅️ Yönetici paneline dön", callback_data="admin:home")],
        ]

        await query.edit_message_text(
            "⚙️ YÖNETİCİ AYARLARI\n\n"
            f"Bakım modu: {status}\n"
            "Buradan fiyatları, bakım modunu ve duyuruları yönetebilirsin.",
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        return


# =====================================================
# KOMUTLAR
# =====================================================

async def start(update, context):
    context.user_data.clear()
    context.user_data["lang"] = "en"
    register_user(update.effective_user)

    await update.effective_message.reply_text(
        tr(context, "choose_language"),
        reply_markup=language_keyboard(),
    )


async def cancel(update, context):
    lang = context.user_data.get("lang", "en")
    context.user_data.clear()
    context.user_data["lang"] = lang

    await update.effective_message.reply_text(tr(context, "cancelled"))


# =====================================================
# BUTON İŞLEMLERİ
# =====================================================

async def callback_handler(update, context):
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    # Yönetici güvenlik kontrolü
    if data.startswith("admin:"):
        if query.from_user.id not in ADMIN_IDS:
            await query.answer("⛔ Yetkiniz yok.", show_alert=True)
            return

        if data == "admin:home":
            await show_admin_section(query, context, "home")
            return

        if data.startswith("admin:ticket:"):
            ticket_id = int(data.rsplit(":", 1)[1])
            with db() as con:
                ticket = con.execute(
                    "SELECT id, telegram_id, message FROM support WHERE id=? AND status='open'",
                    (ticket_id,),
                ).fetchone()

            if not ticket:
                await query.edit_message_text(
                    "Bu destek talebi bulunamadı veya kapatılmış.",
                    reply_markup=admin_back(),
                )
                return

            context.user_data["admin_stage"] = "reply"
            context.user_data["reply_ticket_id"] = ticket_id
            context.user_data["reply_user_id"] = ticket[1]

            await query.edit_message_text(
                f"💬 DESTEK TALEBİ #{ticket_id}\n\n"
                f"Müşteri ID: {ticket[1]}\n"
                f"Mesaj:\n{ticket[2]}\n\n"
                "Şimdi müşteriye göndermek istediğin yanıtı yaz.",
                reply_markup=admin_back(),
            )
            return

        if data == "admin:price":
            buttons = [
                [InlineKeyboardButton(
                    f"{label} — ${get_price(amount):.2f}",
                    callback_data=f"admin:setprice:{amount}",
                )]
                for amount, label in PACKAGES.items()
            ]
            buttons.append([InlineKeyboardButton(
                "⬅️ Geri", callback_data="admin:settings"
            )])
            await query.edit_message_text(
                "💲 Fiyatını değiştirmek istediğin paketi seç:",
                reply_markup=InlineKeyboardMarkup(buttons),
            )
            return

        if data.startswith("admin:setprice:"):
            package = data.rsplit(":", 1)[1]
            if package not in PACKAGES:
                return
            context.user_data["admin_stage"] = "set_price"
            context.user_data["price_package"] = package
            await query.edit_message_text(
                f"{PACKAGES[package]} için yeni USD fiyatını gönder.\n"
                "Örnek: 4.99\n\nİptal için /cancel yaz."
            )
            return

        if data == "admin:maintenance":
            current = get_setting("maintenance", "0")
            new_value = "0" if current == "1" else "1"
            set_setting("maintenance", new_value)
            await query.edit_message_text(
                "🛠 Bakım modu " +
                ("AÇILDI." if new_value == "1" else "KAPATILDI."),
                reply_markup=admin_back(),
            )
            return

        if data == "admin:broadcast":
            context.user_data["admin_stage"] = "broadcast"
            await query.edit_message_text(
                "📢 Tüm kayıtlı kullanıcılara gönderilecek duyuruyu yaz.\n"
                "Bu mesaj yalnızca bot kullanıcılarına gönderilir."
            )
            return

        section = data.split(":", 1)[1]
        await show_admin_section(query, context, section)
        return

    # Dil seçimi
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

    if data == "change_language":
        await query.edit_message_text(
            tr(context, "choose_language"),
            reply_markup=language_keyboard(),
        )
        return

    if data == "orders:mine":
        with db() as con:
            rows = con.execute("""
                SELECT id, package, price, player_id, status, created_at
                FROM orders WHERE telegram_id=?
                ORDER BY id DESC LIMIT 10
            """, (query.from_user.id,)).fetchall()

        if not rows:
            body = tr(context, "no_orders")
        else:
            body = "\n\n".join(
                f"#{r[0]} — {r[1]} UC — ${r[2]:.2f}\n"
                f"PUBG ID: {r[3]}\n"
                f"Durum: {r[4]}\n"
                f"Tarih: {r[5][:19]}"
                for r in rows
            )

        await query.edit_message_text(
            "📜 " + body,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    tr(context, "back"), callback_data="customer:home"
                )
            ]]),
        )
        return

    if data == "customer:home":
        await query.edit_message_text(
            tr(context, "welcome"),
            reply_markup=main_keyboard(context),
        )
        return

    if data == "support:new":
        context.user_data["stage"] = "support"
        await query.edit_message_text(tr(context, "support_prompt"))
        return

    if data == "package:" or data.startswith("package:"):
        if get_setting("maintenance", "0") == "1":
            await query.edit_message_text(tr(context, "maintenance"))
            return

        amount = data.split(":", 1)[1]
        if amount not in PACKAGES:
            await query.edit_message_text(tr(context, "start_again"))
            return

        context.user_data["package"] = amount
        context.user_data["terms_accepted"] = False
        await query.edit_message_text(
            f"{tr(context, 'terms_title')}\n\n"
            f"{PACKAGES[amount]}\n"
            f"${get_price(amount):.2f}\n\n"
            f"{tr(context, 'terms_intro')}",
            reply_markup=terms_keyboard(context),
        )
        return

    if data == "terms_view":
        await query.edit_message_text(
            tr(context, "terms"),
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    tr(context, "back"), callback_data="terms_back"
                )
            ]]),
        )
        return

    if data == "terms_back":
        package = context.user_data.get("package", "")
        await query.edit_message_text(
            f"{tr(context, 'terms_title')}\n\n"
            f"{PACKAGES.get(package, '')}\n"
            f"${get_price(package):.2f}\n\n"
            f"{tr(context, 'terms_intro')}",
            reply_markup=terms_keyboard(context),
        )
        return

    if data == "terms_accept":
        context.user_data["terms_accepted"] = not context.user_data.get(
            "terms_accepted", False
        )
        package = context.user_data.get("package", "")
        await query.edit_message_text(
            f"{tr(context, 'terms_title')}\n\n"
            f"{PACKAGES.get(package, '')}\n"
            f"${get_price(package):.2f}\n\n"
            f"{tr(context, 'terms_intro')}",
            reply_markup=terms_keyboard(context),
        )
        return

    if data == "terms_continue":
        if not context.user_data.get("terms_accepted"):
            await query.answer(tr(context, "terms_required"), show_alert=True)
            return
        context.user_data["stage"] = "player_id"
        await query.edit_message_text(tr(context, "player_id"))
        return

    if data == "payment":
        await query.edit_message_text(
            tr(context, "payment"),
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    tr(context, "finish"), callback_data="finish_demo"
                )],
                [InlineKeyboardButton(
                    tr(context, "cancel"), callback_data="cancel"
                )],
            ]),
        )
        return

    if data == "finish_demo":
        package = context.user_data.get("package")
        player_id = context.user_data.get("player_id")

        if package not in PACKAGES or not player_id:
            await query.edit_message_text(tr(context, "start_again"))
            return

        order_id = save_order(query.from_user, player_id, package)
        lang = context.user_data.get("lang", "en")
        context.user_data.clear()
        context.user_data["lang"] = lang

        try:
            await query.message.reply_sticker(
                sticker="CAACAgIAAxkBAAFZDsxrGpcejaF0h-q3doI9unRSTR7siQACSQIAAladvQoqlwydCFMhDj0E"
            )
        except Exception:
            logger.exception("Duck sticker could not be sent.")
            await query.message.reply_text(tr(context, "sticker_error"))

        await query.message.reply_text(tr(context, "card_notice"))
        await query.edit_message_text(
            tr(context, "demo_done", order_id=order_id)
        )
        return

    if data == "cancel":
        lang = context.user_data.get("lang", "en")
        context.user_data.clear()
        context.user_data["lang"] = lang
        await query.edit_message_text(tr(context, "cancelled"))
        return


# =====================================================
# MESAJ İŞLEMLERİ
# =====================================================

async def text_handler(update, context):
    message = update.effective_message
    user = update.effective_user
    text = (message.text or "").strip()

    # Yönetici işlemleri
    admin_stage = context.user_data.get("admin_stage")
    if admin_stage:
        if user.id not in ADMIN_IDS:
            context.user_data.pop("admin_stage", None)
            return

        if admin_stage == "set_price":
            package = context.user_data.get("price_package")
            try:
                price = float(text.replace(",", "."))
                if price <= 0 or price > 10000:
                    raise ValueError
            except ValueError:
                await message.reply_text(
                    "Geçerli bir fiyat gönder. Örnek: 4.99"
                )
                return

            set_setting(f"price_{package}", f"{price:.2f}")
            context.user_data.pop("admin_stage", None)
            context.user_data.pop("price_package", None)
            await message.reply_text(
                f"✅ {PACKAGES[package]} yeni fiyatı: ${price:.2f}\n"
                "Fiyat güncellendi."
            )
            return

        if admin_stage == "broadcast":
            context.user_data.pop("admin_stage", None)
            with db() as con:
                ids = [
                    r[0] for r in con.execute(
                        "SELECT telegram_id FROM users"
                    ).fetchall()
                ]

            sent = 0
            failed = 0
            for telegram_id in ids:
                try:
                    await context.bot.send_message(
                        chat_id=telegram_id,
                        text="📢 HABIB UC DUYURU\n\n" + text,
                    )
                    sent += 1
                except Exception:
                    failed += 1

            await message.reply_text(
                f"📢 Duyuru tamamlandı.\nGönderilen: {sent}\n"
                f"Gönderilemeyen: {failed}"
            )
            return

        if admin_stage == "reply":
            ticket_id = context.user_data.get("reply_ticket_id")
            target_id = context.user_data.get("reply_user_id")
            try:
                await context.bot.send_message(
                    chat_id=target_id,
                    text="💬 HABIB UC DESTEK YANITI\n\n" + text,
                )
                with db() as con:
                    con.execute(
                        "UPDATE support SET status='answered' WHERE id=?",
                        (ticket_id,),
                    )
                await message.reply_text(
                    f"✅ Yanıt müşteriye gönderildi. Talep #{ticket_id} kapatıldı."
                )
            except Exception:
                logger.exception("Support reply failed.")
                await message.reply_text(
                    "❌ Yanıt gönderilemedi. Müşteri botu başlatmamış veya mesaj gönderimi kapalı olabilir."
                )

            context.user_data.pop("admin_stage", None)
            context.user_data.pop("reply_ticket_id", None)
            context.user_data.pop("reply_user_id", None)
            return

    stage = context.user_data.get("stage")

    if stage == "support":
        if len(text) > 2000:
            await message.reply_text("Mesaj çok uzun. En fazla 2000 karakter gönder.")
            return

        ticket_id = save_support(user, text)
        context.user_data.pop("stage", None)

        await message.reply_text(
            tr(context, "support_sent", ticket_id=ticket_id),
            reply_markup=main_keyboard(context),
        )

        for admin_id in ADMIN_IDS:
            try:
                await context.bot.send_message(
                    admin_id,
                    f"💬 Yeni destek talebi #{ticket_id}\n"
                    f"Müşteri: {user.full_name}\n"
                    f"Telegram ID: {user.id}\n\n{text}",
                )
            except Exception:
                logger.warning("Could not notify admin %s", admin_id)
        return

    if stage == "player_id":
        if not text.isdigit() or not 5 <= len(text) <= 20:
            await message.reply_text(tr(context, "invalid_id"))
            return

        package = context.user_data.get("package")
        if package not in PACKAGES:
            context.user_data.clear()
            await message.reply_text(tr(context, "start_again"))
            return

        context.user_data["player_id"] = text
        context.user_data["stage"] = "payment"

        await message.reply_text(
            tr(
                context,
                "order",
                package=PACKAGES[package],
                player_id=text,
                price=f"{get_price(package):.2f}",
            ),
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    tr(context, "payment"), callback_data="payment"
                )
            ]]),
        )
        return

    await message.reply_text(tr(context, "start_again"))


# =====================================================
# HATA YÖNETİMİ
# =====================================================

async def error_handler(update, context):
    logger.error("Bot error:", exc_info=context.error)


# =====================================================
# BAŞLAT
# =====================================================

def main():
    init_db()

    token = os.environ.get("BOT_TOKEN", "").strip()
    render_url = os.environ.get(
        "RENDER_EXTERNAL_URL", ""
    ).strip().rstrip("/")
    port = int(os.environ.get("PORT", "10000"))

    if not token:
        raise RuntimeError("BOT_TOKEN is not configured.")

    if not render_url.startswith("https://"):
        raise RuntimeError("RENDER_EXTERNAL_URL is missing or is not HTTPS.")

    webhook_path = "habib-telegram-webhook"
    webhook_url = f"{render_url}/{webhook_path}"

    application = Application.builder().token(token).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("admin", admin_panel))
    application.add_handler(CommandHandler("admin8584344458", admin_panel))
    application.add_handler(CommandHandler("cancel", cancel))

    application.add_handler(CallbackQueryHandler(callback_handler))
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler)
    )
    application.add_error_handler(error_handler)

    logger.info("HABIB UC BOT starting.")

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
