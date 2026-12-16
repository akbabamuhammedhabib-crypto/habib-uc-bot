
import asyncio
import logging
import os
import secrets
import sqlite3
import re
import json
import base64
import urllib.request
import urllib.error
from datetime import datetime, timezone

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)
# HTTP client URLs can contain the Telegram bot token; keep them out of logs.
logging.getLogger("httpx").setLevel(logging.WARNING)

# =====================================================
# AYARLAR
# =====================================================

# Accept both the current plural setting and the older singular Render key.
ADMIN_IDS_RAW = (
    os.getenv("ADMIN_IDS", "").strip()
    or os.getenv("ADMIN_ID", "").strip()
)
ADMIN_IDS = {
    int(x.strip())
    for x in ADMIN_IDS_RAW.split(",")
    if x.strip().isdigit()
}

DATABASE_PATH = os.path.abspath(
    os.path.expanduser(os.getenv("DATABASE_PATH", "habib_uc.sqlite3"))
)
DATABASE_BACKUP_DIR = os.path.abspath(
    os.path.expanduser(
        os.getenv(
            "DATABASE_BACKUP_DIR",
            os.path.join(os.path.dirname(DATABASE_PATH), "backups"),
        )
    )
)
try:
    DATABASE_BACKUP_INTERVAL_SECONDS = max(
        3600, int(os.getenv("DATABASE_BACKUP_INTERVAL_HOURS", "24")) * 3600
    )
    DATABASE_BACKUP_RETENTION = min(
        30, max(1, int(os.getenv("DATABASE_BACKUP_RETENTION", "7")))
    )
except ValueError as exc:
    raise RuntimeError("Database backup settings must be valid integers.") from exc

# Midasbuy Türkiye package options (DEMO display only; no payments or UC delivery).
PACKAGES = {
    "30": "30 UC",
    "120": "120 UC",
    "600": "600 UC",
    "1200": "1,200 UC",
    "1800": "1,800 UC",
    "3850": "3,850 UC",
    "8100": "8,100 UC",
    "16200": "16,200 UC",
}

# Illustrative DEMO display prices only, based on Midasbuy Türkiye displayed prices less 2%.
# No real payment or UC delivery is enabled.
DEFAULT_PRICES = {
    "30": 0.48,
    "120": 0.97,
    "600": 9.79,
    "1200": 19.58,
    "1800": 24.49,
    "3850": 48.99,
    "8100": 97.99,
    "16200": 195.99,
}

LANGUAGES = {
    "en": "🇺🇸 English",
    "ar": "🇸🇦 العربية",
    "tr": "🇹🇷 Türkçe",
    "ku": "☀️ Kurdî",
    "ru": "🇷🇺 Русский",
}

TEXTS = {
    "en": {
        "coupon_prompt": "🎟 Send your coupon code.\nType /cancel to cancel.",
        "coupon_invalid": "❌ This coupon is invalid, already used, or belongs to another account. Send the correct code again or type /cancel.",
        "choose_language": "🌍 Choose your language:",
        "welcome": "💛 HABIB UC BOT\n\nWelcome! Please choose a UC package.\n\nDEMO MODE: No real payments or UC delivery.",
        "packages": "Please choose a UC package:",
        "commission_button": "🤝 Commission Partnership",
        "player_id": "Send your PUBG Mobile Player ID (5-20 digits).\nUse /cancel to cancel.",
        "invalid_id": "Please send a Player ID containing 5-20 digits.",
        "order": "📋 ORDER SUMMARY\n\nPackage: {package}\nPrice: ${price}\nPUBG ID: {player_id}\nDiscount: 0%\n\nContinue to the demo payment screen.",
        "payment": "🏦 HABIB COMMUNITY Virtual Payment (DEMO)\n\nDisplay-only demo. No real payment is accepted. Do not send card numbers, CVV codes or banking passwords.",
        "manual_payment": "🧾 Manual payment option (DEMO)",
        "manual_request_saved": "📋 DEMO REQUEST SAVED\n\nRequest number: #{request_id}\nPUBG ID: {player_id}\nPackage: {package}\n\nThis option is for testing only. No real payment is accepted and no UC is loaded.",
        "finish": "Complete payment",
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
        "terms": "📜 TERMS & CONDITIONS\n\n1. Correct PUBG Player ID: Customers are responsible for providing the correct Player ID.\n\n2. UC Delivery: Delivery is unavailable in this demo version.\n\n3. Refunds and transaction review: An unedited, continuous screen recording showing the issue from beginning to end is required. This does not remove consumer rights under applicable law.nds: Applicable consumer protection laws remain in force.\n\n4. Payment safety: Never share card numbers, CVV, banking passwords or verification codes.\n\nNOTICE: HABIB UC is currently in DEMO mode. No real payments or UC top-ups are available.",
        "terms_required": "Please accept the Terms & Conditions first.",
        "change_language": "🌍 Change language",
        "back": "⬅️ Back",
        "my_orders": "📜 My orders",
        "support": "❓ Help",
        "support_prompt": "❓ HELP / SUPPORT\n\nContact us by email: muhammedhabibcomunity@gmail.com\nYou can also send a support message here. Do not include card details, passwords or verification codes.",
        "support_sent": "Your support message was received. Ticket #{ticket_id}.",
        "no_orders": "You have no recorded orders yet.",
        "maintenance": "The bot is temporarily under maintenance. Please try again later.",
        "start_again": "Use /start to begin.",
        "mini_app": "💛 HABIB COMMUNITY Mini App",
        "sticker_error": "The duck sticker could not be sent.",
    },
    "tr": {
        "coupon_prompt": "🎟 Sana ait kupon kodunu gönder.\nİptal etmek için /cancel yaz.",
        "coupon_invalid": "❌ Kupon geçersiz, kullanılmış veya başka hesaba ait. Doğru kodu tekrar gönder ya da /cancel yaz.",
        "choose_language": "🌍 Dilini seç:",
        "welcome": "💛 HABIB UC BOT\n\nHoş geldin! Lütfen bir UC paketi seç.\n\nDEMO MODU: Gerçek ödeme veya UC teslimatı yapılmaz.",
        "packages": "Lütfen bir UC paketi seç:",
        "commission_button": "🤝 Komisyon Ortaklığı",
        "player_id": "PUBG Mobile oyuncu ID'ni gönder (5-20 rakam).\nİptal için /cancel yaz.",
        "invalid_id": "Lütfen 5-20 rakamdan oluşan bir PUBG ID gönder.",
        "order": "📋 SİPARİŞ ÖZETİ\n\nPaket: {package}\nFiyat: ${price}\nPUBG ID: {player_id}\nİndirim: %0\n\nDemo ödeme ekranına geçebilirsin.",
        "payment": "🏦 HABIB COMMUNITY Sanal Ödeme (DEMO)\n\nYalnızca arayüz demosudur. Gerçek ödeme alınmaz. Kart numarası, CVV, banka şifresi veya doğrulama kodu gönderme.",
        "manual_payment": "🧾 Manuel ödeme seçeneği (DEMO)",
        "manual_request_saved": "📋 DEMO İSTEĞİN KAYDEDİLDİ\n\nİstek numarası: #{request_id}\nPUBG ID: {player_id}\nPaket: {package}\n\nBu seçenek yalnızca test içindir. Gerçek ödeme alınmaz ve UC yüklemesi yapılmaz.",
        "finish": "Ödemeyi tamamla",
        "cancel": "İptal",
        "cancelled": "İşlem iptal edildi. Yeniden başlamak için /start yaz.",
        "demo_done": "Demo tamamlandı. Gerçek ödeme veya UC teslimatı yapılmadı. Demo siparişi #{order_id} kaydedildi.",
        "card_notice": "Kart bilgisi alınmadı veya saklanmadı.",
        "terms_title": "📜 HABIB UC – KULLANIM KOŞULLARI",
        "terms_intro": "Devam etmeden önce lütfen koşulları oku.",
        "view_terms": "📄 Sözleşmeyi görüntüle",
        "agree": "☐ Sözleşmeyi kabul ediyorum",
        "agreed": "☑ Sözleşmeyi kabul ediyorum",
        "continue": "Devam et",
        "terms": "📜 KULLANIM KOŞULLARI\n\n1. Doğru PUBG ID: Müşteri doğru oyuncu ID'sini vermekten sorumludur.\n\n2. UC Teslimatı: Bu demo sürümünde teslimat yapılmaz.\n\n3. İade ve işlem incelemesi: İade veya teslimat sorunu incelemesi için kesintisiz, baştan sona ekran kaydı zorunludur. Bu şart yasal tüketici haklarını ortadan kaldırmaz.\n\n4. Güvenlik: Kart numaranı, CVV kodunu, banka şifreni veya doğrulama kodlarını paylaşma.\n\nUYARI: HABIB UC DEMO modundadır. Gerçek ödeme veya UC yüklemesi yapılmaz.",
        "terms_required": "Devam etmeden önce sözleşmeyi kabul et.",
        "change_language": "🌍 Dil değiştir",
        "back": "⬅️ Geri",
        "my_orders": "📜 Siparişlerim",
        "support": "❓ Yardım / Destek",
        "support_prompt": "❓ YARDIM / DESTEK\n\nE-posta: muhammedhabibcomunity@gmail.com\nBuradan da destek mesajı gönderebilirsin. Kart bilgisi, şifre veya doğrulama kodu gönderme.",
        "support_sent": "Destek mesajın alındı. Talep numaran: #{ticket_id}.",
        "no_orders": "Henüz kayıtlı siparişin yok.",
        "maintenance": "Bot geçici olarak bakımda. Lütfen daha sonra tekrar dene.",
        "start_again": "Başlamak için /start yaz.",
        "mini_app": "💛 HABIB COMMUNITY Mini Uygulama",
        "sticker_error": "Ördek sticker'ı gönderilemedi.",
    },
    "ar": {
        "coupon_prompt": "🎟 أرسل رمز القسيمة الخاص بك.\nأرسل /cancel للإلغاء.",
        "coupon_invalid": "❌ رمز القسيمة غير صالح أو مستخدم بالفعل أو تابع لحساب آخر. أرسل الرمز الصحيح مجدداً أو /cancel.",
        "choose_language": "🌍 اختر لغتك:",
        "welcome": "💛 HABIB UC BOT\n\nمرحباً بك! يرجى اختيار باقة UC.\n\nالوضع التجريبي: لا توجد مدفوعات حقيقية أو تسليم UC.",
        "packages": "يرجى اختيار باقة UC:",
        "commission_button": "🤝 الشراكة بالعمولة",
        "player_id": "أرسل معرف لاعب PUBG Mobile (من 5 إلى 20 رقماً).\nللإلغاء أرسل /cancel.",
        "invalid_id": "يرجى إرسال معرف مكوّن من 5 إلى 20 رقماً.",
        "order": "📋 ملخص الطلب\n\nالباقة: {package}\nالسعر: ${price}\nمعرف PUBG: {player_id}\nالخصم: 0%\n\nيمكنك المتابعة إلى شاشة الدفع التجريبية.",
        "payment": "🏦 الدفع الافتراضي من HABIB COMMUNITY (تجريبي)\n\nعرض تجريبي فقط. لا نقبل مدفوعات حقيقية. لا ترسل بيانات البطاقة أو CVV أو كلمة مرور البنك.",
        "manual_payment": "🧾 خيار الدفع اليدوي (تجريبي)",
        "manual_request_saved": "📋 تم حفظ طلبك التجريبي\n\nرقم الطلب: #{request_id}\nمعرف PUBG: {player_id}\nالباقة: {package}\n\nهذا الخيار للاختبار فقط. لا يتم قبول أي دفعة حقيقية ولا يتم شحن UC.",
        "finish": "إكمال الدفع التجريبي",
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
        "terms": "📜 الشروط والأحكام\n\n1. معرف PUBG الصحيح: العميل مسؤول عن تقديم المعرف الصحيح.\n\n2. تسليم UC: التسليم غير متاح في النسخة التجريبية.\n\n3. الاسترداد ومراجعة المعاملة: يلزم تسجيل شاشة متواصل وغير معدل يوضح المشكلة من البداية إلى النهاية. ولا يلغي ذلك حقوق المستهلك القانونية.\n\n4. الأمان: لا تشارك بيانات البطاقة أو CVV أو كلمات المرور أو رموز التحقق.\n\nتنبيه: HABIB UC في الوضع التجريبي ولا توجد مدفوعات أو شحن UC حقيقي.",
        "terms_required": "يرجى الموافقة على الشروط أولاً.",
        "change_language": "🌍 تغيير اللغة",
        "back": "⬅️ رجوع",
        "my_orders": "📜 طلباتي",
        "support": "❓ المساعدة",
        "support_prompt": "❓ المساعدة / الدعم\n\nالبريد الإلكتروني: muhammedhabibcomunity@gmail.com\nيمكنك أيضاً إرسال رسالة دعم هنا. لا ترسل بيانات البطاقة أو كلمات المرور أو رموز التحقق.",
        "support_sent": "تم استلام رسالتك. رقم التذكرة #{ticket_id}.",
        "no_orders": "ليس لديك طلبات مسجلة حتى الآن.",
        "maintenance": "البوت تحت الصيانة مؤقتاً. يرجى المحاولة لاحقاً.",
        "start_again": "أرسل /start للبدء.",
        "mini_app": "💛 تطبيق HABIB COMMUNITY",
        "sticker_error": "تعذر إرسال ملصق البطة.",
    },
    "ru": {
        "coupon_prompt": "🎟 Отправьте свой промокод.\nДля отмены отправьте /cancel.",
        "coupon_invalid": "❌ Промокод недействителен, уже использован или принадлежит другому аккаунту. Отправьте правильный код ещё раз или /cancel.",
        "choose_language": "🌍 Выберите язык:",
        "welcome": "💛 HABIB UC BOT\n\nДобро пожаловать! Выберите пакет UC.\n\nДЕМО-РЕЖИМ: реальные платежи и зачисление UC не выполняются.",
        "packages": "Выберите пакет UC:",
        "commission_button": "🤝 Партнёрская программа",
        "player_id": "Отправьте ваш игровой ID PUBG Mobile (от 5 до 20 цифр).\nДля отмены отправьте /cancel.",
        "invalid_id": "Отправьте игровой ID, состоящий из 5–20 цифр.",
        "order": "📋 ДЕТАЛИ ЗАКАЗА\n\nПакет: {package}\nЦена: ${price}\nID PUBG: {player_id}\nСкидка: 0%\n\nМожно перейти к демонстрационному экрану оплаты.",
        "payment": "🏦 Виртуальная оплата HABIB COMMUNITY (ДЕМО)\n\nЭто только демонстрация интерфейса. Реальная оплата не принимается. Не отправляйте номера карт, CVV, пароли от банка или коды подтверждения.",
        "manual_payment": "🧾 Ручной способ оплаты (ДЕМО)",
        "manual_request_saved": "📋 ДЕМО-ЗАЯВКА СОХРАНЕНА\n\nНомер заявки: #{request_id}\nID PUBG: {player_id}\nПакет: {package}\n\nЭта функция предназначена только для тестирования. Реальная оплата не принимается, UC не начисляется.",
        "finish": "Завершить демонстрацию",
        "cancel": "Отмена",
        "cancelled": "Операция отменена. Отправьте /start, чтобы начать заново.",
        "demo_done": "Демонстрация завершена. Реальная оплата и зачисление UC не выполнялись. Демо-заказ №{order_id} сохранён.",
        "card_notice": "Данные банковской карты не собирались и не сохранялись.",
        "terms_title": "📜 HABIB UC — УСЛОВИЯ И ПОЛОЖЕНИЯ",
        "terms_intro": "Перед продолжением ознакомьтесь с условиями.",
        "view_terms": "📄 Посмотреть условия",
        "agree": "☐ Я принимаю условия",
        "agreed": "☑ Я принимаю условия",
        "continue": "Продолжить",
        "terms": "📜 УСЛОВИЯ И ПОЛОЖЕНИЯ\n\n1. Правильный ID PUBG: пользователь отвечает за правильность указанного игрового ID.\n\n2. Зачисление UC: в этой демо-версии зачисление UC недоступно.\n\n3. Возврат и проверка операции: обязательна непрерывная неизменённая запись экрана, показывающая проблему от начала до конца. Это не ограничивает законные права потребителя.\n\n4. Безопасность платежей: никогда не сообщайте номера карт, CVV, банковские пароли или коды подтверждения.\n\nВНИМАНИЕ: HABIB UC работает в ДЕМО-режиме. Реальные платежи и пополнение UC недоступны.",
        "terms_required": "Сначала примите условия и положения.",
        "change_language": "🌍 Изменить язык",
        "back": "⬅️ Назад",
        "my_orders": "📜 Мои заказы",
        "support": "❓ Помощь / Поддержка",
        "support_prompt": "❓ ПОМОЩЬ / ПОДДЕРЖКА\n\nЭлектронная почта: muhammedhabibcomunity@gmail.com\nВы также можете отправить сообщение в поддержку здесь. Не отправляйте данные карты, пароли или коды подтверждения.",
        "support_sent": "Ваше сообщение получено. Номер обращения: #{ticket_id}.",
        "no_orders": "У вас пока нет сохранённых заказов.",
        "maintenance": "Бот временно находится на техническом обслуживании. Попробуйте позже.",
        "start_again": "Отправьте /start, чтобы начать.",
        "mini_app": "💛 Мини-приложение HABIB COMMUNITY",
        "sticker_error": "Не удалось отправить стикер с утёнком.",
    },
    "ku": {
        "coupon_prompt": "🎟 Koda kuponê xwe bişîne.\nJi bo betalkirinê /cancel binivîse.",
        "coupon_invalid": "❌ Koda kuponê nederbasdar e, hatiye bikaranîn an jî ya hesabekî din e. Koda rast dîsa bişîne an /cancel binivîse.",
        "choose_language": "🌍 Zimanê xwe hilbijêre:",
        "welcome": "💛 HABIB UC BOT\n\nBi xêr hatî! Ji kerema xwe pakêtek UC hilbijêre.\n\nMODA DEMO: Dayîna rastîn an radestkirina UC tune ye.",
        "packages": "Ji kerema xwe pakêtek UC hilbijêre:",
        "commission_button": "🤝 Hevkariya Komîsyonê",
        "player_id": "Nasnameya PUBG Mobile bişîne (5-20 hejmar).\nJi bo betalkirinê /cancel binivîse.",
        "invalid_id": "Ji kerema xwe nasnameyek bi 5 heta 20 hejmaran bişîne.",
        "order": "📋 KURTEYA SIPARÎŞÊ\n\nPakêt: {package}\nBihayê: ${price}\nNasnameya PUBG: {player_id}\nDaxistin: 0%\n\nTu dikarî derbasî ekrana demo bibî.",
        "payment": "🏦 Dravdana Virtual ya HABIB COMMUNITY (DEMO)\n\nTenê demo ye. Pereyên rastîn nayên wergirtin. Agahiyên kartê an şîfreyên bankê nenêre.",
        "manual_payment": "🧾 Vebijarka dravdana destî (DEMO)",
        "manual_request_saved": "📋 DAXWAZA DEMO HATE TOMARKIRIN\n\nHejmara daxwazê: #{request_id}\nNasnameya PUBG: {player_id}\nPakêt: {package}\n\nEv vebijark tenê ji bo ceribandinê ye. Pereyên rastîn nayên wergirtin û UC nayê barkirin.",
        "finish": "Dravdana demo temam bike",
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
        "terms": "📜 MERC Û ŞERT\n\n1. Nasnameya rast a PUBG: Kiriyar berpirsiyar e ku nasnameya rast bide.\n\n2. Radestkirina UC: Di vê guhertoya demo de radestkirin tune ye.\n\n3. Vegerandin û lêkolîna kiryarê: tomarkirina ekranê ya bêqutî û bêguherandin ku pirsgirêkê ji destpêkê heta dawiyê nîşan dide pêwîst e. Ev mafên qanûnî yên xerîdar tune nake.ndin: Qanûnên parastina xerîdar ên derbasdar tên sepandin.\n\n4. Ewlehî: Agahiyên kartê, CVV, şîfre an kodên piştrastkirinê parve neke.\n\nAGAHÎ: HABIB UC di moda DEMO de ye. Dayîn an barkirina UC ya rastîn tune ye.",
        "terms_required": "Ji kerema xwe pêşî mercan qebûl bike.",
        "change_language": "🌍 Ziman biguherîne",
        "back": "⬅️ Vegere",
        "my_orders": "📜 Siparîşên min",
        "support": "❓ Alîkarî",
        "support_prompt": "❓ ALÎKARÎ / PIŞTGIRÎ\n\nE-name: muhammedhabibcomunity@gmail.com\nTu dikarî li vir jî peyama piştgiriyê bişînî. Agahiyên kartê, şîfre an kodên piştrastkirinê nenêre.",
        "support_sent": "Peyama te hat wergirtin. Hejmara daxwazê: #{ticket_id}.",
        "no_orders": "Hêj tu siparîşên te yên tomarkirî tune ne.",
        "maintenance": "Bot demkî di bin çêkirinê de ye. Paşê dîsa biceribîne.",
        "start_again": "Ji bo destpêkirinê /start binivîse.",
        "mini_app": "💛 Mini App ya HABIB COMMUNITY",
        "sticker_error": "Şiklê ordekê nehat şandin.",
    },
}

def local_payment_notice(context):
    notices = {
        "en": "This is a design demo only. Do not enter card details. Card information is not collected or stored. No real payment or UC delivery takes place.",
        "tr": "Bu yalnızca tasarım demosudur. Kart bilgisi girme. Kart bilgisi alınmaz veya saklanmaz. Gerçek ödeme ya da UC teslimatı yapılmaz.",
        "ar": "هذا عرض تصميم فقط. لا تدخل بيانات البطاقة. لا يتم جمع بيانات البطاقة أو تخزينها. لا توجد مدفوعات حقيقية أو تسليم UC.",
        "ku": "Ev tenê demo ya sêwirandinê ye. Agahiyên kartê nenivîse. Agahiyên kartê nayên wergirtin an tomarkirin. Dayîna rastîn an radestkirina UC tune ye.",
        "ru": "Это только демонстрация интерфейса. Не вводите данные карты. Данные карты не собираются и не сохраняются. Реальная оплата и зачисление UC не выполняются.",
    }
    return notices.get(context.user_data.get("lang", "en"), notices["en"])


COMMISSION_FLOW_TEXTS = {
 "tr":{"status_approved":"✅ Başvurun onaylandı (DEMO).\nReferans kodun: {code}\nPUBG bağlantın: {pubg}\nSteam bağlantın: {steam}\nGerçek kazanç veya ödeme yapılmaz.","status_pending":"⏳ Başvurun inceleme aşamasında.","status_rejected":"Başvurun reddedilmiş. Yeni başvuru için yönetici değerlendirmesi gerekir.","status_missing":"Bu Telegram hesabıyla yapılmış bir başvuru bulunamadı.","status_error":"Durum şu anda alınamadı. Biraz sonra tekrar dene.","back":"⬅️ Geri","apply_button":"📝 Başvuru yap (DEMO)","status_button":"🔎 Başvuru durumum","apply_prompt":"🤝 KOMİSYON ORTAKLIĞI BAŞVURUSU — DEMO\n\nBaşvurunun devam etmesi için tanıtım yaptığın Telegram kanalını veya grubunu gösteren, kullanıcı adın ve Telegram profilin anlaşılır biçimde görünen kesintisiz ekran kaydını video olarak gönder.\nVideo zorunludur. Fotoğraf veya metin kabul edilmez. Kart, şifre veya banka bilgisi gönderme.\n\nVideo site yönetim paneline aktarılır ve başvuru DEMO olarak incelenir. Gerçek ödeme yapılmaz.\nİptal etmek için /cancel yaz.","cancelled":"Komisyon ortaklığı başvurusu iptal edildi.","text_guard":"Başvuruyu tamamlamak için zorunlu ekran kaydını video olarak gönder. İptal: /cancel","video_error":"Lütfen ekran kaydını video dosyası olarak gönder. Fotoğraf kabul edilmiyor.","admin_missing":"Başvuru şu anda alınamıyor: yönetici hesabı yapılandırılmamış.","save_error":"Başvuru kaydedilemedi. Biraz sonra tekrar dene.","saved":"✅ DEMO başvurun kaydedildi.\nBaşvuru numarası: #{id}","forwarded":"\nEkran kaydı yöneticiye iletildi.","forward_error":"\nBaşvuru kaydedildi; yöneticiye Telegram iletiminde sorun oldu.","site_uploaded":"\nSite video kaydı yüklendi; yönetim panelinden izlenebilir.","site_failed":"\nVideo siteye yüklenemedi; yöneticiye Telegram üzerinden iletildi.","review":"\nSonuç yönetici incelemesinden sonra bildirilir. Gerçek komisyon veya ödeme yapılmaz."},
 "en":{"status_approved":"✅ Your application was approved (DEMO).\nReferral code: {code}\nPUBG link: {pubg}\nSteam link: {steam}\nNo real earnings or payments are made.","status_pending":"⏳ Your application is under review.","status_rejected":"Your application was declined. Contact an administrator for guidance before reapplying.","status_missing":"No application was found for this Telegram account.","status_error":"Your status is temporarily unavailable. Please try again later.","back":"⬅️ Back","apply_button":"📝 Apply (DEMO)","status_button":"🔎 My application status","apply_prompt":"🤝 COMMISSION PARTNERSHIP APPLICATION — DEMO\n\nSend a continuous screen-recording video showing the Telegram channel or group you promoted, with your username and profile clearly visible.\nVideo is required; photos and text are not accepted. Do not send card, password or bank details.\n\nThe video is transferred to the website admin panel for DEMO review. No real payment is made.\nSend /cancel to cancel.","cancelled":"Commission partnership application cancelled.","text_guard":"To complete the application, send the required screen-recording video. Cancel: /cancel","video_error":"Please send the screen recording as a video file. Photos are not accepted.","admin_missing":"Applications are temporarily unavailable: the administrator account is not configured.","save_error":"Your application could not be saved. Please try again later.","saved":"✅ Your DEMO application was saved.\nApplication number: #{id}","forwarded":"\nThe video was forwarded to the administrator on Telegram.","forward_error":"\nThe application was saved, but Telegram forwarding to the administrator failed.","site_uploaded":"\nThe video was uploaded to the website and can be viewed in the admin panel.","site_failed":"\nThe video could not be uploaded to the website; it was sent to the administrator on Telegram.","review":"\nThe administrator will review your application. No real commission or payment is made."},
 "ru":{"status_approved":"✅ Ваша заявка одобрена (ДЕМО).\nРеферальный код: {code}\nСсылка PUBG: {pubg}\nСсылка Steam: {steam}\nРеальные выплаты не производятся.","status_pending":"⏳ Ваша заявка находится на рассмотрении.","status_rejected":"Заявка отклонена. Перед повторной подачей обратитесь к администратору.","status_missing":"Для этого аккаунта Telegram заявка не найдена.","status_error":"Статус временно недоступен. Попробуйте позже.","back":"⬅️ Назад","apply_button":"📝 Подать заявку (ДЕМО)","status_button":"🔎 Статус моей заявки","apply_prompt":"🤝 ЗАЯВКА НА ПАРТНЁРСТВО — ДЕМО\n\nОтправьте непрерывную видеозапись экрана, показывающую рекламируемый канал или группу Telegram; ваше имя пользователя и профиль должны быть хорошо видны.\nВидео обязательно; фотографии и текст не принимаются. Не отправляйте данные карты, пароли или банковские данные.\n\nВидео передаётся в панель сайта для проверки в ДЕМО-режиме. Реальные выплаты не производятся.\nДля отмены отправьте /cancel.","cancelled":"Заявка на партнёрство отменена.","text_guard":"Для завершения заявки отправьте обязательную видеозапись экрана. Отмена: /cancel","video_error":"Отправьте запись экрана в виде видеофайла. Фотографии не принимаются.","admin_missing":"Приём заявок временно недоступен: аккаунт администратора не настроен.","save_error":"Не удалось сохранить заявку. Попробуйте позже.","saved":"✅ Ваша ДЕМО-заявка сохранена.\nНомер заявки: #{id}","forwarded":"\nВидео отправлено администратору в Telegram.","forward_error":"\nЗаявка сохранена, но отправить видео администратору в Telegram не удалось.","site_uploaded":"\nВидео загружено на сайт и доступно в панели администратора.","site_failed":"\nНе удалось загрузить видео на сайт; оно отправлено администратору в Telegram.","review":"\nРезультат будет сообщён после проверки администратором. Реальные комиссии и выплаты не производятся."},
 "ar":{"status_approved":"✅ تمت الموافقة على طلبك (تجريبي).\nرمز الإحالة: {code}\nرابط PUBG: {pubg}\nرابط Steam: {steam}\nلا توجد أرباح أو مدفوعات حقيقية.","status_pending":"⏳ طلبك قيد المراجعة.","status_rejected":"تم رفض الطلب. تواصل مع المسؤول قبل إعادة التقديم.","status_missing":"لم يتم العثور على طلب لهذا الحساب في تيليجرام.","status_error":"الحالة غير متاحة مؤقتاً. حاول لاحقاً.","back":"⬅️ رجوع","apply_button":"📝 تقديم طلب (تجريبي)","status_button":"🔎 حالة طلبي","apply_prompt":"🤝 طلب الشراكة بالعمولة — تجريبي\n\nأرسل فيديو تسجيل شاشة متواصلاً يوضح قناة أو مجموعة تيليجرام التي روّجت لها، مع ظهور اسم المستخدم والملف الشخصي بوضوح.\nالفيديو إلزامي؛ لا تُقبل الصور أو الرسائل النصية. لا ترسل بيانات البطاقة أو كلمات المرور أو البيانات المصرفية.\n\nيُنقل الفيديو إلى لوحة إدارة الموقع للمراجعة التجريبية. لا تُجرى مدفوعات حقيقية.\nللإلغاء أرسل /cancel.","cancelled":"تم إلغاء طلب الشراكة بالعمولة.","text_guard":"لإكمال الطلب، أرسل فيديو تسجيل الشاشة المطلوب. للإلغاء: /cancel","video_error":"يرجى إرسال تسجيل الشاشة كملف فيديو. لا تُقبل الصور.","admin_missing":"تقديم الطلبات غير متاح مؤقتاً: حساب المسؤول غير مُعدّ.","save_error":"تعذر حفظ طلبك. حاول مرة أخرى لاحقاً.","saved":"✅ تم حفظ طلبك التجريبي.\nرقم الطلب: #{id}","forwarded":"\nتم إرسال الفيديو إلى المسؤول عبر تيليجرام.","forward_error":"\nتم حفظ الطلب، لكن تعذّر إرسال الفيديو إلى المسؤول عبر تيليجرام.","site_uploaded":"\nتم رفع الفيديو إلى الموقع ويمكن مشاهدته في لوحة الإدارة.","site_failed":"\nتعذر رفع الفيديو إلى الموقع؛ تم إرساله إلى المسؤول عبر تيليجرام.","review":"\nسيتم إبلاغك بالنتيجة بعد مراجعة المسؤول. لا توجد عمولات أو مدفوعات حقيقية."},
 "ku":{"status_approved":"✅ Serlêdana te hate pejirandin (DEMO).\nKoda referansê: {code}\nGirêdana PUBG: {pubg}\nGirêdana Steam: {steam}\nQezenc an dravdana rastîn tune ye.","status_pending":"⏳ Serlêdana te di bin nirxandinê de ye.","status_rejected":"Serlêdana te hate redkirin. Berî serlêdana nû bi rêveber re têkilî bike.","status_missing":"Ji bo vê hesabê Telegramê serlêdan nehat dîtin.","status_error":"Rewş niha nayê dîtin. Paşê dîsa biceribîne.","back":"⬅️ Vegere","apply_button":"📝 Serlêdan bike (DEMO)","status_button":"🔎 Rewşa serlêdana min","apply_prompt":"🤝 SERLÊDANA HEVKARIYA KOMÎSYONÊ — DEMO\n\nVîdyoyeke tomarkirina ekranê ya bêqutî bişîne ku kanala an koma Telegramê ya te pêşve birî nîşan bide; divê navê bikarhêner û profîla te eşkere xuya bin.\nVîdyo pêwîst e; wêne û nivîs nayên qebûlkirin. Agahiyên kartê, şîfre an bankê nenêre.\n\nVîdyo ji bo nirxandina DEMO tê veguhastin panela rêveberiyê ya malperê. Dravdana rastîn tune ye.\nJi bo betalkirinê /cancel binivîse.","cancelled":"Serlêdana hevkariya komîsyonê hate betalkirin.","text_guard":"Ji bo temamkirina serlêdanê vîdyoya tomarkirina ekranê ya pêwîst bişîne. Betalkirin: /cancel","video_error":"Ji kerema xwe tomarkirina ekranê wekî pelê vîdyoyê bişîne. Wêne nayên qebûlkirin.","admin_missing":"Serlêdan niha nayên wergirtin: hesabê rêveberiyê nehatiye mîhengkirin.","save_error":"Serlêdana te nehat tomarkirin. Paşê dîsa biceribîne.","saved":"✅ Serlêdana DEMO ya te hate tomarkirin.\nHejmara serlêdanê: #{id}","forwarded":"\nVîdyo bi rêya Telegramê ji rêveber re hate şandin.","forward_error":"\nSerlêdan hate tomarkirin, lê şandina vîdyoyê ji rêveber re bi ser neket.","site_uploaded":"\nVîdyo li malperê hate barkirin û di panela rêveberiyê de tê dîtin.","site_failed":"\nVîdyo li malperê nehat barkirin; bi rêya Telegramê ji rêveber re hate şandin.","review":"\nEncam piştî nirxandina rêveberiyê tê ragihandin. Komîsyon an dravdana rastîn tune ye."}
}
MISC_TRANSLATIONS = {
    "access_denied": {"tr":misc_text(context, "access_denied"),"en":"⛔ You do not have permission to access this feature.","ru":"⛔ У вас нет доступа к этой функции.","ar":"⛔ ليس لديك إذن للوصول إلى هذه الميزة.","ku":"⛔ Tu destûra gihîştina vê taybetmendiyê tune."},
    "expired_confirmation": {"tr":misc_text(context, "expired_confirmation"),"en":"This confirmation has expired. You can enter the code again.","ru":"Срок действия подтверждения истёк. Вы можете ввести код ещё раз.","ar":"انتهت صلاحية هذا التأكيد. يمكنك إدخال الرمز مرة أخرى.","ku":"Ev pejirandin êdî derbasdar nîne. Tu dikarî kodê careke din binivîsî."},
    "invalid_request": {"tr":misc_text(context, "invalid_request"),"en":"Invalid request.","ru":"Недопустимый запрос.","ar":"طلب غير صالح.","ku":"Daxwaza nederbasdar."},
    "request_not_found": {"tr":misc_text(context, "request_not_found"),"en":"The request could not be found or has already been completed.","ru":"Запрос не найден или уже выполнен.","ar":"لم يتم العثور على الطلب أو تم إكماله بالفعل.","ku":"Daxwaz nehat dîtin an berê hatiye temamkirin."},
    "select_package_first": {"tr":misc_text(context, "select_package_first"),"en":"Please select your package and PUBG ID first.","ru":"Сначала выберите пакет и укажите PUBG ID.","ar":"يرجى اختيار الباقة ومعرّف PUBG أولاً.","ku":"Pêşî pakêt û PUBG ID-ya xwe hilbijêre."},
    "message_too_long": {"tr":misc_text(context, "message_too_long"),"en":"Your message is too long. Please send no more than 2,000 characters.","ru":"Сообщение слишком длинное. Отправьте не более 2000 символов.","ar":"الرسالة طويلة جداً. يرجى إرسال 2000 حرف كحد أقصى.","ku":"Peyam pir dirêj e. Herî zêde 2000 tîpan bişîne."},
}
def misc_text(context, key):
    lang = context.user_data.get("lang", "en")
    return MISC_TRANSLATIONS.get(key, {}).get(lang, MISC_TRANSLATIONS.get(key, {}).get("en", key))

def commission_flow_text(context, key, **values):
    lang = context.user_data.get("lang", "en")
    template = COMMISSION_FLOW_TEXTS.get(lang, COMMISSION_FLOW_TEXTS["en"]).get(key, COMMISSION_FLOW_TEXTS["en"].get(key, key))
    return template.format(**values)

def tr(context, key, **kwargs):
    lang = context.user_data.get("lang", "en")
    template = TEXTS.get(lang, TEXTS["en"]).get(
        key, TEXTS["en"].get(key, key)
    )
    return template.format(**kwargs)


# =====================================================
# VERİTABANI
# =====================================================

COMMUNITY_API_URL = os.getenv("COMMUNITY_API_URL", "https://habib-community-secure.onrender.com").rstrip("/")
INTEGRATION_API_KEY = os.getenv("INTEGRATION_API_KEY", "").strip()

def community_post(path, payload):
    if not INTEGRATION_API_KEY:
        return
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        COMMUNITY_API_URL + path, data=data,
        headers={"Content-Type": "application/json", "X-Integration-Key": INTEGRATION_API_KEY},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            raw = response.read(4096)
            try:
                return json.loads(raw.decode("utf-8"))
            except Exception:
                return {"ok": True}
    except Exception as exc:
        logger.warning("Community integration event failed: %s", type(exc).__name__)
        return None


def migrate_legacy_sqlite():
    """Copy existing SQLite rows to Neon archive; idempotent and non-destructive."""
    if not COMMUNITY_API_URL or not INTEGRATION_API_KEY:
        logger.warning
        log_fn("Legacy migration skipped: community API credentials are missing.")
        return
    if not os.path.isfile(DATABASE_PATH):
        return
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    migrated = 0
    try:
        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        for table_row in tables:
            table = table_row["name"]
            quoted = '"' + table.replace('"', '""') + '"'
            info = connection.execute(f"PRAGMA table_info({quoted})").fetchall()
            primary = [r["name"] for r in sorted(info, key=lambda x: x["pk"]) if r["pk"]]
            rows = connection.execute(f"SELECT rowid AS __legacy_rowid__, * FROM {quoted}").fetchall()
            batch = []
            for row in rows:
                record = dict(row)
                rowid = record.pop("__legacy_rowid__", None)
                if primary:
                    key = json.dumps([record.get(col) for col in primary], ensure_ascii=False, separators=(",", ":"))
                else:
                    key = str(rowid)
                batch.append({"key": key, "record": record})
                if len(batch) >= 40:
                    migrated += _send_legacy_batch(table, batch)
                    batch = []
            if batch:
                migrated += _send_legacy_batch(table, batch)
        logger.info
        logger.info("Legacy SQLite migration checked; %s records newly archived in Neon.", migrated)
    except Exception as exc:
        logger.exception
        logger.exception("Legacy SQLite migration failed: %s", type(exc).__name__)
    finally:
        connection.close()


def _send_legacy_batch(table, records):
    payload = json.dumps({
        "service": "pubg_mobile",
        "table": table,
        "records": records,
    }, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        COMMUNITY_API_URL + "/api/integration/legacy-import",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "X-Integration-Key": INTEGRATION_API_KEY,
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=12) as response:
        result = json.loads(response.read().decode("utf-8"))
    return int(result.get("inserted", 0))




class _EmptyCursor:
    rowcount = 0
    lastrowid = None
    def fetchone(self):
        return None
    def fetchall(self):
        return []
    def __iter__(self):
        return iter([])


class _PgCursor:
    def __init__(self, cursor, first=None, has_first=False, lastrowid=None):
        self._cursor = cursor
        self._first = first
        self._has_first = has_first
        self.lastrowid = lastrowid
    @property
    def rowcount(self):
        return self._cursor.rowcount
    def fetchone(self):
        if self._has_first:
            self._has_first = False
            return self._first
        return self._cursor.fetchone()
    def fetchall(self):
        rows = []
        if self._has_first:
            self._has_first = False
            rows.append(self._first)
        rows.extend(self._cursor.fetchall())
        return rows
    def __iter__(self):
        if self._has_first:
            self._has_first = False
            yield self._first
        yield from self._cursor


class _PgCompatConnection:
    """Small SQLite-compatible layer for the bot's existing SQL on Neon Postgres."""
    def __init__(self, dsn, service):
        import psycopg2
        from psycopg2.extras import DictCursor
        self._conn = psycopg2.connect(dsn, cursor_factory=DictCursor, connect_timeout=12)
        self._service = service

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        finally:
            self._conn.close()
        return False

    def execute(self, sql, params=()):
        import re
        statement = str(sql).strip()
        pragma = re.match(r"PRAGMA\s+table_info\s*\(\s*['\"]?([A-Za-z0-9_]+)['\"]?\s*\)", statement, re.I)
        if pragma:
            table = pragma.group(1)
            if self._service == "steam" and table == "demo_orders":
                table = "steam_demo_orders"
            cur = self._conn.cursor()
            cur.execute(
                "SELECT ordinal_position - 1 AS cid, column_name AS name, data_type AS type, "
                "CASE WHEN is_nullable='NO' THEN 1 ELSE 0 END AS notnull, "
                "column_default AS dflt_value, 0 AS pk "
                "FROM information_schema.columns WHERE table_schema='public' AND table_name=%s "
                "ORDER BY ordinal_position",
                (table,),
            )
            return _PgCursor(cur)
        if re.match(r"PRAGMA\b", statement, re.I):
            return _EmptyCursor()

        if self._service == "steam":
            statement = re.sub(r"\bdemo_orders\b", "steam_demo_orders", statement, flags=re.I)

        ignored_insert = bool(re.match(r"INSERT\s+OR\s+IGNORE\s+INTO\b", statement, re.I))
        if ignored_insert:
            statement = re.sub(r"^INSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", statement, count=1, flags=re.I)
            statement = statement.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"

        statement = re.sub(r"\bINTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT\b", "BIGSERIAL PRIMARY KEY", statement, flags=re.I)
        statement = re.sub(r"\bINTEGER\b", "BIGINT", statement, flags=re.I)
        statement = re.sub(r"\bREAL\b", "DOUBLE PRECISION", statement, flags=re.I)
        statement = statement.replace("?", "%s")

        target = re.match(r"INSERT\s+INTO\s+([A-Za-z0-9_]+)", statement, re.I)
        auto_id_tables = {"orders", "manual_requests", "support"}
        if self._service == "steam":
            auto_id_tables.add("steam_demo_orders")
        auto_return = bool(
            target and target.group(1).lower() in auto_id_tables
            and not re.search(r"\bRETURNING\b", statement, re.I)
            and not ignored_insert
        )
        if auto_return:
            statement = statement.rstrip().rstrip(";") + " RETURNING id"

        cur = self._conn.cursor()
        cur.execute(statement, params or ())
        if auto_return:
            first = cur.fetchone()
            return _PgCursor(cur, first, first is not None, first["id"] if first else None)
        return _PgCursor(cur)

    def close(self):
        self._conn.close()


def db():
    dsn = os.getenv("DATABASE_URL", "").strip()
    if dsn:
        return _PgCompatConnection(dsn, "pubg")
    parent = os.path.dirname(DATABASE_PATH)
    if parent:
        os.makedirs(parent, exist_ok=True)
    con = sqlite3.connect(DATABASE_PATH, timeout=20)
    con.execute("PRAGMA busy_timeout=20000")
    con.execute("PRAGMA foreign_keys=ON")
    return con


def init_db():
    with db() as con:
        # WAL improves reliability when multiple bot updates access SQLite.
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=FULL")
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
            CREATE TABLE IF NOT EXISTS manual_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT,
                player_id TEXT NOT NULL,
                package TEXT NOT NULL,
                price REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                completed_at TEXT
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
            CREATE TABLE IF NOT EXISTS joke_code_uses (
                telegram_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                used_at TEXT NOT NULL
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
                active INTEGER DEFAULT 1,
                created_at TEXT,
                user_id INTEGER,
                milestone INTEGER,
                used_by INTEGER,
                used_at TEXT,
                used_order_id INTEGER
            )
        """)
        # Eski veritabanlarina yeni alanlari guvenli sekilde ekle.
        for table, column, definition in [
            ("orders", "original_price", "REAL DEFAULT 0"),
            ("orders", "discount_percent", "INTEGER DEFAULT 0"),
            ("orders", "coupon_code", "TEXT"),
            ("coupons", "user_id", "INTEGER"),
            ("coupons", "milestone", "INTEGER"),
            ("coupons", "used_by", "INTEGER"),
            ("coupons", "used_at", "TEXT"),
            ("coupons", "used_order_id", "INTEGER"),
        ]:
            existing = {row[1] for row in con.execute(f"PRAGMA table_info({table})")}
            if column not in existing:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        con.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_coupon_user_milestone
            ON coupons(user_id, milestone)
        """)
        # HABIB10'u yalnızca bir kez oluştur. Kullanılınca kod DB'de yenilendiği
        # için yeniden başlatmada eski kodun tekrar açılmasını engelle.
        existing_general_10 = con.execute(
            "SELECT 1 FROM coupons WHERE percent=10 AND user_id IS NULL AND milestone IS NULL LIMIT 1"
        ).fetchone()
        if not existing_general_10:
            con.execute("""
                INSERT INTO coupons(
                    code, percent, active, created_at, user_id, milestone
                ) VALUES('HABIB10', 10, 1, ?, NULL, NULL)
            """, (datetime.now(timezone.utc).isoformat(),))
        con.execute(
            "INSERT OR IGNORE INTO settings(key, value) VALUES('maintenance', '0')"
        )
        for package, price in DEFAULT_PRICES.items():
            con.execute(
                "INSERT OR IGNORE INTO settings(key, value) VALUES(?, ?)",
                (f"price_{package}", str(price)),
            )


def backup_database():
    """Create a consistent SQLite backup and keep only the newest backups."""
    if os.getenv("DATABASE_URL", "").strip():
        return None
    if not os.path.isfile(DATABASE_PATH):
        return None

    os.makedirs(DATABASE_BACKUP_DIR, exist_ok=True)
    database_name = os.path.basename(DATABASE_PATH)
    stem, _extension = os.path.splitext(database_name)
    prefix = f"{stem}_backup_"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = os.path.join(
        DATABASE_BACKUP_DIR, f"{prefix}{stamp}.sqlite3"
    )

    source = sqlite3.connect(DATABASE_PATH, timeout=20)
    destination = sqlite3.connect(backup_path, timeout=20)
    try:
        source.execute("PRAGMA busy_timeout=20000")
        source.backup(destination)
        check = destination.execute("PRAGMA integrity_check").fetchone()
        if not check or check[0] != "ok":
            raise RuntimeError("SQLite backup integrity check failed.")
        destination.commit()
    except Exception:
        destination.close()
        source.close()
        try:
            os.remove(backup_path)
        except OSError:
            pass
        raise
    else:
        destination.close()
        source.close()

    backups = sorted(
        os.path.join(DATABASE_BACKUP_DIR, name)
        for name in os.listdir(DATABASE_BACKUP_DIR)
        if name.startswith(prefix) and name.endswith(".sqlite3")
    )
    for old_backup in backups[:-DATABASE_BACKUP_RETENTION]:
        try:
            os.remove(old_backup)
        except OSError:
            logger.warning("Could not remove an expired database backup.")

    logger.info("Database backup completed.")
    return backup_path


async def database_backup_loop():
    while True:
        await asyncio.sleep(DATABASE_BACKUP_INTERVAL_SECONDS)
        try:
            await asyncio.to_thread(backup_database)
        except Exception:
            logger.exception("Scheduled database backup failed.")


async def application_post_init(application):
    application.bot_data["database_backup_task"] = asyncio.create_task(
        database_backup_loop()
    )


async def application_post_shutdown(application):
    task = application.bot_data.get("database_backup_task")
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    try:
        await asyncio.to_thread(backup_database)
    except Exception:
        logger.exception("Final database backup failed.")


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
    # Fixed display-only demo prices; ignore older database price settings.
    return float(DEFAULT_PRICES.get(str(package), 0.0))


def format_demo_price(package):
    value = get_price(package)
    return f"${value:.2f}"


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


def validate_coupon(code, user_id):
    code = (code or "").strip().upper()
    if not code:
        return None
    # Şaka kuponu: sınırsız kullanımlı, yalnızca demo fiyatını sıfırlar.
    if code == "5000UCHEDIYESI":
        return {"code": "5000UCHediyesi", "percent": 100, "unlimited_demo": True}
    with db() as con:
        row = con.execute("""
            SELECT code, percent FROM coupons
            WHERE code=? AND (user_id=? OR user_id IS NULL)
              AND active=1 AND used_by IS NULL
        """, (code, user_id)).fetchone()
    return {"code": row[0], "percent": int(row[1])} if row else None


def coupon_progress(user_id):
    with db() as con:
        count = con.execute("""
            SELECT COUNT(*) FROM orders
            WHERE telegram_id=? AND CAST(package AS INTEGER)>=1800
              AND status='demo_completed'
        """, (user_id,)).fetchone()[0]
        coupons = con.execute("""
            SELECT code, percent, milestone, used_by
            FROM coupons WHERE user_id=? ORDER BY milestone
        """, (user_id,)).fetchall()
    return count, coupons


def award_milestone_coupons(con, user_id, qualified_count):
    rewards = []
    for milestone, percent in ((10, 10), (30, 50), (100, 100)):
        if qualified_count < milestone:
            continue
        exists = con.execute(
            "SELECT 1 FROM coupons WHERE user_id=? AND milestone=?",
            (user_id, milestone),
        ).fetchone()
        if exists:
            continue
        code = f"HABIB{percent}-{secrets.token_hex(3).upper()}"
        con.execute("""
            INSERT INTO coupons(
                code, percent, active, created_at, user_id, milestone
            ) VALUES(?, ?, 1, ?, ?, ?)
        """, (
            code, percent, datetime.now(timezone.utc).isoformat(),
            user_id, milestone,
        ))
        rewards.append((code, percent, milestone))
    return rewards


def save_order(user, player_id, package, coupon_code=None, discount_percent=0):
    base_price = get_price(package)
    discount_percent = int(discount_percent or 0)
    final_price = round(base_price * (100 - discount_percent) / 100, 2)
    now = datetime.now(timezone.utc).isoformat()

    with db() as con:
        used_coupon = None
        if coupon_code and coupon_code.strip().upper() != "5000UCHEDIYESI":
            used_coupon = con.execute("""
                SELECT code, percent, milestone FROM coupons
                WHERE code=? AND (user_id=? OR user_id IS NULL)
                  AND active=1 AND used_by IS NULL
            """, (coupon_code.upper(), user.id)).fetchone()
            if not used_coupon or int(used_coupon[1]) != discount_percent:
                raise ValueError("Kupon geçersiz, kullanılmış veya bu hesaba ait değil.")

        cur = con.execute("""
            INSERT INTO orders(
                telegram_id, username, full_name, player_id,
                package, uc_amount, price, status, created_at,
                original_price, discount_percent, coupon_code
            )
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user.id, user.username or "", user.full_name or "", player_id,
            package, int(package), final_price, "demo_completed", now,
            base_price, discount_percent, coupon_code.upper() if coupon_code else None,
        ))
        order_id = cur.lastrowid

        if used_coupon:
            changed = con.execute("""
                UPDATE coupons SET used_by=?, used_at=?, used_order_id=?, active=0
                WHERE code=? AND user_id=? AND active=1 AND used_by IS NULL
            """, (user.id, now, order_id, used_coupon[0], user.id)).rowcount
            if changed != 1:
                raise ValueError("Kupon aynı anda başka bir işlemde kullanılmış.")

            # Milestone ödülleri tek kullanımlıktır; kullanıldıktan sonra yenilenmez.
            # Genel/normal kuponlar ise kod değiştirilerek yeniden etkinleştirilir.
            if used_coupon[2] is None:
                while True:
                    new_prefix = "".join(
                        secrets.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
                        for _ in range(3)
                    )
                    new_code = new_prefix + used_coupon[0][3:]
                    collision = con.execute(
                        "SELECT 1 FROM coupons WHERE code=?",
                        (new_code,),
                    ).fetchone()
                    if not collision:
                        break

                # Normal kuponun kodu yenilenir ve tekrar aktif edilir.
                con.execute(
                    """
                    UPDATE coupons
                    SET code=?, active=1, used_by=NULL, used_at=NULL, used_order_id=NULL
                    WHERE code=? AND (user_id=? OR user_id IS NULL)
                    """,
                    (new_code, used_coupon[0], user.id),
                )

        qualified_count = 0
        rewards = []
        if int(package) >= 1800:
            qualified_count = con.execute("""
                SELECT COUNT(*) FROM orders
                WHERE telegram_id=? AND CAST(package AS INTEGER)>=1800
                  AND status='demo_completed'
            """, (user.id,)).fetchone()[0]
            rewards = award_milestone_coupons(con, user.id, qualified_count)

    community_post("/api/integration/order", {"service":"pubg_mobile","externalOrderId":str(order_id),"telegramId":user.id,"username":user.username or "","package":f"{package} UC"})
    return order_id, final_price, rewards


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
        [InlineKeyboardButton("🇷🇺 Русский", callback_data="language:ru")],
    ])


def main_keyboard(context):
    rows = []
    items = list(PACKAGES.items())

    for i in range(len(items)):
        row = []
        for amount, label in items[i:i + 1]:
            row.append(InlineKeyboardButton(
                f" {label} — {format_demo_price(amount)} (-2%)",
                callback_data=f"package:{amount}",
            ))
        rows.append(row)

    rows.extend([
        [InlineKeyboardButton(tr(context, "commission_button"), callback_data="commission:info")],
        [
            InlineKeyboardButton(
                tr(context, "my_orders"), callback_data="orders:mine"
            ),
            InlineKeyboardButton(
                tr(context, "support"), callback_data="support:new"
            ),
        ],
        [
            InlineKeyboardButton({"en":"🎟 My coupons / Progress","tr":"🎟 Kuponlarım / İlerlemem","ar":"🎟 قسائمي / التقدم","ku":"🎟 Kuponên min / Pêşketin","ru":"🎟 Мои купоны / Прогресс"}.get(context.user_data.get("lang","en"),"🎟 My coupons / Progress"), callback_data="coupon:progress")
        ],
        [
            InlineKeyboardButton(
                tr(context, "mini_app"),
                web_app=WebAppInfo(
                    url=f"https://akbabamuhammedhabib-crypto.github.io/habib-uc-bot/miniapp.html?source=uc&lang={context.user_data.get('lang', 'tr')}"
                ),
            )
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
            InlineKeyboardButton("📋 Tüm Kodlar", callback_data="admin:all_codes"),
        ],
        [
            InlineKeyboardButton("🎭 Şaka Kodu", callback_data="admin:joke_code"),
            InlineKeyboardButton("📊 İstatistikler", callback_data="admin:stats"),
        ],
        [
            InlineKeyboardButton("📋 İstek Listesi", callback_data="admin:manual_requests"),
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


def order_summary_text(context):
    package = context.user_data.get("package", "")
    player_id = context.user_data.get("player_id", "")
    base = get_price(package)
    coupon = context.user_data.get("coupon")
    percent = int(coupon["percent"]) if coupon else 0
    final = round(base * (100 - percent) / 100, 2)
    lang = context.user_data.get("lang", "en")
    labels = {
        "tr": ("📋 SİPARİŞ ÖZETİ", "Paket", "PUBG ID", "İndirim", "Kupon", "Toplam"),
        "en": ("📋 ORDER SUMMARY", "Package", "PUBG ID", "Discount", "Coupon", "Total"),
        "ar": ("📋 ملخص الطلب", "الباقة", "معرف PUBG", "الخصم", "القسيمة", "الإجمالي"),
        "ku": ("📋 KURTEYA SIPARÎŞÊ", "Pakêt", "Nasnameya PUBG", "Daxistin", "Kupon", "Tevahî"),
        "ru": ("📋 ДЕТАЛИ ЗАКАЗА", "Пакет", "ID PUBG", "Скидка", "Купон", "Итого"),
    }
    title, package_label, id_label, discount_label, coupon_label, total_label = labels.get(lang, labels["en"])
    coupon_line = coupon["code"] if coupon else ("Yok" if lang == "tr" else "None")
    return (
        f"{title}\n\n{package_label}: {PACKAGES.get(package, package)}"
        f"\n{id_label}: {player_id}\n{discount_label}: %{percent}"
        f"\n{coupon_label}: {coupon_line}"
        f"\n{total_label}: {format_demo_price(package)}"
        "\n\nDEMO: Bu yalnızca örnek gösterim fiyatıdır. Gerçek ödeme veya UC teslimatı yapılmaz."
    )


def order_summary_keyboard(context):
    rows = []
    if context.user_data.get("package") != "50":
        rows.append([InlineKeyboardButton({"en":"🎟 Enter coupon code","tr":"🎟 Kupon kodu gir","ar":"🎟 أدخل رمز القسيمة","ku":"🎟 Koda kuponê binivîse","ru":"🎟 Ввести купон"}.get(context.user_data.get("lang","en"),"🎟 Enter coupon code"), callback_data="coupon:enter")])
    if context.user_data.get("coupon"):
        rows.append([InlineKeyboardButton({"en":"❌ Remove coupon","tr":"❌ Kuponu kaldır","ar":"❌ إزالة القسيمة","ku":"❌ Kuponê rake","ru":"❌ Удалить купон"}.get(context.user_data.get("lang","en"),"❌ Remove coupon"), callback_data="coupon:remove")])
    rows.append([InlineKeyboardButton(tr(context, "payment"), callback_data="payment")])
    rows.append([InlineKeyboardButton(tr(context, "cancel"), callback_data="cancel")])
    return InlineKeyboardMarkup(rows)


# =====================================================
# YÖNETİCİ KOMUTU
# =====================================================

async def admin_panel(update, context):
    user = update.effective_user
    if not user or user.id not in ADMIN_IDS:
        await update.effective_message.reply_text("⛔ Erişim yetkiniz yok.")
        return

    await update.effective_message.reply_text(
        "💛 HABIB UC — YÖNETİCİ PANELİ\n\n"
        f"👤 {user.full_name}\n"
        f"🆔 {user.id}\n\n"
        "Yönetim bölümünü seç:",
        reply_markup=admin_keyboard(),
    )


async def show_admin_orders(query, period="all"):
    filters = {
        "today": ("date(created_at)=date('now')", "BUGÜN"),
        "7d": ("datetime(created_at)>=datetime('now','-7 days')", "SON 7 GÜN"),
        "30d": ("datetime(created_at)>=datetime('now','-30 days')", "SON 30 GÜN"),
        "all": ("1=1", "TÜM ZAMANLAR"),
    }
    where, label = filters.get(period, filters["all"])
    with db() as con:
        rows = con.execute(f"""
            SELECT id, full_name, username, telegram_id, player_id,
                   package, price, status, created_at
            FROM orders WHERE {where}
            ORDER BY id DESC LIMIT 12
        """).fetchall()
        total = con.execute(
            f"SELECT COUNT(*) FROM orders WHERE {where}"
        ).fetchone()[0]

    lines = [
        f"#{r[0]} | {r[5]} UC | DEMO\n"
        f"👤 {r[1]} (@{r[2] or 'yok'})\n"
        f"🆔 Telegram: {r[3]} | PUBG: {r[4]}\n"
        f"Durum: {r[7]}\nTarih: {r[8][:16].replace('T', ' ')}"
        for r in rows
    ]
    body = "\n\n".join(lines) if lines else "Bu tarih aralığında sipariş yok."
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Bugün", callback_data="admin:orders:today"),
            InlineKeyboardButton("7 gün", callback_data="admin:orders:7d"),
            InlineKeyboardButton("30 gün", callback_data="admin:orders:30d"),
            InlineKeyboardButton("Tümü", callback_data="admin:orders:all"),
        ],
        [InlineKeyboardButton("⬅️ Yönetici paneline dön", callback_data="admin:home")],
    ])
    await query.edit_message_text(
        f"📦 SİPARİŞLER — {label}\nToplam kayıt: {total}\n\n{body}",
        reply_markup=keyboard,
    )


async def show_admin_stats(query, period="all"):
    periods = {
        "today": ("date(created_at)=date('now')", "BUGÜN"),
        "7d": ("datetime(created_at)>=datetime('now','-7 days')", "SON 7 GÜN"),
        "30d": ("datetime(created_at)>=datetime('now','-30 days')", "SON 30 GÜN"),
        "all": ("1=1", "TÜM ZAMANLAR"),
    }
    where, label = periods.get(period, periods["all"])
    with db() as con:
        orders, uc, demo_total, original_total = con.execute(f"""
            SELECT COUNT(*), COALESCE(SUM(uc_amount), 0),
                   COALESCE(SUM(price), 0),
                   COALESCE(SUM(CASE WHEN original_price > 0 THEN original_price ELSE price END), 0)
            FROM orders WHERE {where}
        """).fetchone()
        customers = con.execute(
            f"SELECT COUNT(DISTINCT telegram_id) FROM orders WHERE {where}"
        ).fetchone()[0]
        discounts = max(0.0, float(original_total or 0) - float(demo_total or 0))
        popular = con.execute(f"""
            SELECT package, COUNT(*) AS amount
            FROM orders WHERE {where}
            GROUP BY package ORDER BY amount DESC, CAST(package AS INTEGER) DESC
            LIMIT 1
        """).fetchone()
        coupon_uses = con.execute(f"""
            SELECT COUNT(*) FROM orders
            WHERE {where} AND coupon_code IS NOT NULL AND coupon_code!=''
        """).fetchone()[0]
        tickets = con.execute(
            "SELECT COUNT(*) FROM support WHERE status='open'"
        ).fetchone()[0]
        all_customers = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    popular_text = f"{popular[0]} UC ({popular[1]} sipariş)" if popular else "Henüz yok"
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Bugün", callback_data="admin:stats:today"),
            InlineKeyboardButton("7 gün", callback_data="admin:stats:7d"),
            InlineKeyboardButton("30 gün", callback_data="admin:stats:30d"),
            InlineKeyboardButton("Tümü", callback_data="admin:stats:all"),
        ],
        [InlineKeyboardButton("🔄 Yenile", callback_data=f"admin:stats:{period}")],
        [InlineKeyboardButton("⬅️ Yönetici paneline dön", callback_data="admin:home")],
    ])
    await query.edit_message_text(
        f"📊 İSTATİSTİKLER — {label}\n\n"
        f"📦 Demo sipariş sayısı: {orders}\n"
        f"👥 Sipariş veren müşteri: {customers}\n"
        f"👤 Toplam kayıtlı kullanıcı: {all_customers}\n"
        f"🪙 Demo UC toplamı: {int(uc or 0):,}\n"
        f"🏆 En popüler paket: {popular_text}\n"
        f"🎟 Kullanılan kupon: {coupon_uses}\n"
        " Demo indirim tutarı gösterilmez.\n"
        " Demo toplamı gösterilmez.\n"
        f"💬 Açık destek talebi: {tickets}\n\n"
        "⚠️ Bunlar yalnızca demo kayıtlarıdır; gerçek satış, tahsilat veya gelir değildir.",
        reply_markup=keyboard,
    )


async def show_admin_customer(query, context, customer_id):
    with db() as con:
        user = con.execute("""
            SELECT telegram_id, full_name, username, first_seen
            FROM users WHERE telegram_id=?
        """, (customer_id,)).fetchone()
        stats = con.execute("""
            SELECT COUNT(*), COALESCE(SUM(price), 0),
                   COALESCE(SUM(uc_amount), 0), MAX(created_at)
            FROM orders WHERE telegram_id=?
        """, (customer_id,)).fetchone()
        coupons = con.execute("""
            SELECT code, percent, milestone, active, used_by, created_at
            FROM coupons WHERE user_id=? ORDER BY created_at DESC
        """, (customer_id,)).fetchall()

    if not user:
        await query.edit_message_text(
            "Bu müşteri kaydı bulunamadı.", reply_markup=admin_back()
        )
        return

    coupon_lines = []
    for row in coupons[:15]:
        status = "Kullanıldı" if row[4] is not None else (
            "Aktif" if row[3] else "Pasif"
        )
        target = f" — {row[2]} alışveriş ödülü" if row[2] else ""
        coupon_lines.append(f"🎟 {row[0]} — %{row[1]} — {status}{target}")
    coupon_text = "\n".join(coupon_lines) if coupon_lines else "Henüz kazanılmış kupon yok."

    await query.edit_message_text(
        "👤 MÜŞTERİ DETAYI\n\n"
        f"Ad: {user[1]}\nKullanıcı adı: @{user[2] or 'yok'}\n"
        f"Telegram ID: {user[0]}\nKayıt: {user[3][:10] if user[3] else 'Bilinmiyor'}\n\n"
        f"📦 Toplam demo sipariş: {stats[0]}\n"
        f"🪙 Demo UC toplamı: {stats[2]:,}\n"
        " Demo sipariş değeri gösterilmez.\n"
        f"Son sipariş: {stats[3][:16].replace('T', ' ') if stats[3] else 'Yok'}\n\n"
        "🎟 KAZANILAN KUPONLAR\n" + coupon_text
        + "\n\nNot: Sipariş tutarları demo değeridir; gerçek gelir değildir.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("✉️ Bu müşteriye mesaj gönder", callback_data=f"admin:message:{customer_id}")],
            [InlineKeyboardButton("⬅️ Müşteri listesi", callback_data="admin:customers")],
            [InlineKeyboardButton("⬅️ Yönetici paneli", callback_data="admin:home")],
        ]),
    )


async def show_admin_section(query, context, section):
    if section == "home":
        await query.edit_message_text(
            "💛 HABIB UC — YÖNETİCİ PANELİ\n\nBölüm seç:",
            reply_markup=admin_keyboard(),
        )
        return

    if section == "orders":
        await show_admin_orders(query, "all")
        return

    if section == "manual_requests":
        with db() as con:
            rows = con.execute("""
                SELECT id, telegram_id, username, full_name, player_id,
                       package, price, created_at
                FROM manual_requests
                WHERE status='pending'
                ORDER BY id DESC LIMIT 30
            """).fetchall()
        if not rows:
            await query.edit_message_text(
                "📋 İSTEK LİSTESİ\n\nBekleyen demo isteği yok.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔄 Yenile", callback_data="admin:manual_requests")],
                    [InlineKeyboardButton("⬅️ Yönetici paneli", callback_data="admin:home")],
                ]),
            )
            return

        lines = []
        buttons = []
        for row in rows:
            request_id, telegram_id, username, full_name, player_id, package, price, created_at = row
            shown_name = full_name or "İsim yok"
            shown_username = f"@{username}" if username else "Kullanıcı adı yok"
            lines.append(
                f"#{request_id} — {shown_name} ({shown_username})\n"
                f"Telegram ID: {telegram_id}\nPUBG ID: {player_id}\n"
                f"Paket: {PACKAGES.get(package, package)} | DEMO\n"
                f"Tarih: {created_at[:16].replace('T', ' ')}"
            )
            buttons.append([InlineKeyboardButton(
                f"🟢 ✓ Demo isteğini tamamla #{request_id}",
                callback_data=f"admin:manual_done:{request_id}",
            )])
        buttons.extend([
            [InlineKeyboardButton("🔄 Yenile", callback_data="admin:manual_requests")],
            [InlineKeyboardButton("⬅️ Yönetici paneli", callback_data="admin:home")],
        ])
        await query.edit_message_text(
            "📋 İSTEK LİSTESİ — BEKLEYEN DEMO İSTEKLERİ\n\n"
            + "\n\n".join(lines)
            + "\n\n⚠️ Bu liste test amaçlıdır. Gerçek ödeme veya UC yüklemesi yapılmaz. "
              "Yeşil tik yalnızca müşteriye demo bildirimi gönderir.",
            reply_markup=InlineKeyboardMarkup(buttons),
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

        if not rows:
            await query.edit_message_text(
                "Henüz müşteri yok.", reply_markup=admin_back()
            )
            return

        lines = [
            f"👤 {r[1]} (@{r[2] or 'yok'})\n"
            f"🆔 {r[0]} | Sipariş: {r[3]} | DEMO"
            for r in rows
        ]
        buttons = [
            [InlineKeyboardButton(
                f"👤 {r[1][:22]} — {r[3]} sipariş",
                callback_data=f"admin:customer:{r[0]}",
            )]
            for r in rows
        ]
        buttons.append([InlineKeyboardButton(
            "⬅️ Yönetici paneline dön", callback_data="admin:home"
        )])
        await query.edit_message_text(
            "👥 MÜŞTERİLER — Son 20 kayıt\n\n"
            + "\n\n".join(lines)
            + "\n\nDetay ve mesaj ekranı için müşterinin butonuna bas.",
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        return

    if section == "coupons":
        with db() as con:
            rows = con.execute("""
                SELECT code, percent, active, user_id, used_by, milestone
                FROM coupons
                WHERE used_by IS NULL
                ORDER BY created_at DESC LIMIT 20
            """).fetchall()
            total = con.execute("SELECT COUNT(*) FROM coupons").fetchone()[0]
            active_count = con.execute(
                "SELECT COUNT(*) FROM coupons WHERE active=1 AND used_by IS NULL"
            ).fetchone()[0]
            used_count = con.execute(
                "SELECT COUNT(*) FROM coupons WHERE used_by IS NOT NULL"
            ).fetchone()[0]

        lines = []
        buttons = []
        for row in rows:
            code, percent, active, owner_id, used_by, milestone = row
            status = "🔴 Kullanıldı" if used_by is not None else (
                "🟢 Aktif" if active else "⚪ Pasif"
            )
            owner = f" | Kullanıcı: {owner_id}" if owner_id else " | Genel"
            reward = f" | {milestone} alışveriş ödülü" if milestone else ""
            lines.append(f"🎟 {code} — %{percent} — {status}{owner}{reward}")
            if owner_id is None and used_by is None:
                buttons.append([InlineKeyboardButton(
                    ("⏸ Devre dışı: " if active else "▶️ Etkinleştir: ") + code[:28],
                    callback_data=f"admin:coupon:toggle:{code}",
                )])

        body = "\n".join(lines) if lines else "Kayıtlı kupon yok."
        buttons = [
            [InlineKeyboardButton("➕ Yeni kupon oluştur", callback_data="admin:coupon:create")],
            [InlineKeyboardButton("📜 Kullanım geçmişi", callback_data="admin:coupon:history")],
        ] + buttons[:12] + [
            [InlineKeyboardButton("🔄 Yenile", callback_data="admin:coupons")],
            [InlineKeyboardButton("⬅️ Yönetici paneline dön", callback_data="admin:home")],
        ]
        await query.edit_message_text(
            "🎟 KUPON YÖNETİMİ\n\n"
            f"Toplam: {total} | Aktif: {active_count} | Kullanılmış: {used_count}\n\n"
            + body
            + "\n\nOtomatik ödüller: 10 / 30 / 100 adet 1800 UC+ demo siparişi. "
            "Ödül kuponları tek kullanımlıktır. Buradan genel kuponları açıp kapatabilirsin. "
            "Bu sistem demo amaçlıdır; gerçek ödeme veya UC teslimatı yoktur.",
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        return

    if section == "coupon_history":
        with db() as con:
            rows = con.execute("""
                SELECT c.code, c.percent, c.used_by, c.used_at,
                       c.used_order_id, u.full_name
                FROM coupons c
                LEFT JOIN users u ON u.telegram_id=c.used_by
                WHERE c.used_by IS NOT NULL
                ORDER BY c.used_at DESC LIMIT 25
            """).fetchall()
        if rows:
            body = "\n\n".join(
                f"🎟 {r[0]} — %{r[1]}\n"
                f"👤 {r[5] or 'Kullanıcı'} | ID: {r[2]}\n"
                f"📦 Sipariş: #{r[4] or 'Bilinmiyor'}\n"
                f"🕒 {r[3] or 'Tarih yok'}"
                for r in rows
            )
        else:
            body = "Henüz kullanılmış kupon yok."
        await query.edit_message_text(
            "📜 KUPON KULLANIM GEÇMİŞİ\n\n" + body,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⬅️ Kupon yönetimi", callback_data="admin:coupons")],
                [InlineKeyboardButton("⬅️ Yönetici paneli", callback_data="admin:home")],
            ]),
        )
        return

    if section == "all_codes":
        with db() as con:
            rows = con.execute(
                "SELECT code, percent, active, user_id, used_by, milestone FROM coupons ORDER BY created_at DESC"
            ).fetchall()
        if rows:
            body = "\n".join(
                f"{r[0]} — %{r[1]} — "
                f"{'Kullanıldı' if r[4] is not None else ('Aktif' if r[2] else 'Pasif')} "
                f"| Kullanıcı: {r[3] if r[3] is not None else 'Genel'}"
                for r in rows
            )
        else:
            body = "Kayıtlı kupon yok."
        await query.edit_message_text(
            "📋 TÜM KODLAR\n\n" + body,
            reply_markup=admin_back(),
        )
        return

    if section == "joke_code":
        with db() as con:
            rows = con.execute("""
                SELECT username, full_name, telegram_id, used_at
                FROM joke_code_uses
                ORDER BY used_at DESC
                LIMIT 100
            """).fetchall()
            total = con.execute(
                "SELECT COUNT(*) FROM joke_code_uses"
            ).fetchone()[0]
        if rows:
            details = "\n\n".join(
                f"{i}. @{row[0] if row[0] else 'kullanıcı adı yok'}"
                f" — {row[1] or 'İsim yok'}"
                f" | ID: {row[2]}"
                f" | {row[3][:16].replace('T', ' ')}"
                for i, row in enumerate(rows, 1)
            )
        else:
            details = "Henüz bu kodu onaylayarak kullanan yok."
        await query.edit_message_text(
            "🎭 ŞAKA KODU — KULLANANLAR\n\n"
            "Kod: 5000UCHediyesi | %100 demo indirim | Sınırsız\n"
            f"Toplam katılımcı: {total}\n\n{details}\n\n"
            "⚠️ Yalnızca demo kaydıdır; gerçek 5000 UC veya para verilmez.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔄 Yenile", callback_data="admin:joke_code")],
                [InlineKeyboardButton("⬅️ Yönetici paneline dön", callback_data="admin:home")],
            ]),
        )
        return

    if section == "stats":
        await show_admin_stats(query, "all")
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
            "Buradan bakım modunu ve duyuruları yönetebilirsin.",
            reply_markup=InlineKeyboardMarkup(buttons),
        )
        return


# =====================================================
# KOMUTLAR
# =====================================================

async def start(update, context):
    # Mini App demo tamamlandıktan sonra /start=demo_done ile geri dönüş.
    if context.args and context.args[0] == "demo_done":
        context.user_data.clear()
        context.user_data["lang"] = "tr"
        register_user(update.effective_user)
        await update.effective_message.reply_text(
            '🔴 📧 <a href="https://mail.google.com/mail/?view=cm&amp;to=muhammedhabibcomunity%40gmail.com">HELP</a>\n\n'
            "✅ DEMO İŞLEMİ TAMAMLANDI!\n\n"
            "Kart bilgileriniz alınmadı veya kaydedilmedi.\n"
            "Gerçek ödeme alınmadı ve UC yüklemesi yapılmadı.",
            parse_mode="HTML",
        )
        await update.effective_message.reply_sticker(
            "CAACAgIAAxkBAAFZDsxrGpcejaF0h-q3doI9unRSTR7siQACSQIAAladvQoqlwydCFMhDj0E"
        )
        return

    context.user_data.clear()
    context.user_data["lang"] = "en"
    register_user(update.effective_user)
    if context.args and context.args[0].startswith("ref_"):
        community_post("/api/integration/referral", {"service":"pubg_mobile","code":context.args[0][4:],"telegramId":update.effective_user.id,"username":update.effective_user.username or ""})

    await update.effective_message.reply_text(
        '🔴 📧 <a href="https://mail.google.com/mail/?view=cm&amp;to=muhammedhabibcomunity%40gmail.com">HELP</a>\n\n' + tr(context, "choose_language"),
        reply_markup=language_keyboard(),
        parse_mode="HTML",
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

    if data == "joke:confirm":
        pending = context.user_data.pop("pending_joke_code_user", None)
        if not pending or pending.get("telegram_id") != query.from_user.id:
            await query.edit_message_text("Bu onay artık geçerli değil. Kodu yeniden girebilirsin.")
            return
        with db() as con:
            con.execute("""
                INSERT OR IGNORE INTO joke_code_uses(
                    telegram_id, username, full_name, used_at
                ) VALUES(?, ?, ?, ?)
            """, (
                pending["telegram_id"], pending.get("username"),
                pending.get("full_name", ""),
                datetime.now(timezone.utc).isoformat(),
            ))
        context.user_data["coupon"] = {
            "code": "5000UCHediyesi", "percent": 100, "unlimited_demo": True
        }
        await query.edit_message_text(
            "🎭 Şaka kuponu uygulandı: %100 demo indirim. Gerçek UC verilmez.\n\n"
            + order_summary_text(context),
            reply_markup=order_summary_keyboard(context),
        )
        try:
            await query.message.reply_sticker(
                sticker="CAACAgIAAxkBAAFZEn1rGuyPfLyf6oQJMBiaBzLHG51A_AACEj0AAhJzsUqHrGWw3GuUwz0E"
            )
        except Exception:
            logger.info("Joke-code sticker could not be sent.")
        return

    if data == "joke:decline":
        context.user_data.pop("pending_joke_code_user", None)
        context.user_data["stage"] = "coupon"
        await query.edit_message_text(
            "Tamam, kullanıcı adı kaydı yapılmadı. Başka kupon kodu gönderebilir veya /cancel yazabilirsin."
        )
        return

    # Yönetici güvenlik kontrolü
    if data.startswith("admin:"):
        if query.from_user.id not in ADMIN_IDS:
            await query.answer(misc_text(context, "access_denied"), show_alert=True)
            return

        if data == "admin:manual_requests":
            await show_admin_section(query, context, "manual_requests")
            return

        if data.startswith("admin:manual_done:"):
            try:
                request_id = int(data.rsplit(":", 1)[1])
            except ValueError:
                await query.answer("Geçersiz istek.", show_alert=True)
                return
            with db() as con:
                row = con.execute("""
                    SELECT telegram_id, player_id, package
                    FROM manual_requests
                    WHERE id=? AND status='pending'
                """, (request_id,)).fetchone()
                if not row:
                    await query.answer("İstek bulunamadı veya daha önce tamamlandı.", show_alert=True)
                    await show_admin_section(query, context, "manual_requests")
                    return
                con.execute("""
                    UPDATE manual_requests SET status='processing'
                    WHERE id=? AND status='pending'
                """, (request_id,))
            try:
                await context.bot.send_message(
                    chat_id=row[0],
                    text=(
                        "✅ HABIB UC — DEMO BİLDİRİMİ\n\n"
                        f"PUBG ID: {row[1]}\nPaket: {row[2]} UC\n\n"
                        "Demo isteğin tamamlandı olarak işaretlendi. "
                        "Bu test sürümünde gerçek ödeme alınmadı ve UC yüklenmedi."
                    ),
                )
                with db() as con:
                    con.execute("""
                        UPDATE manual_requests
                        SET status='demo_completed', completed_at=?
                        WHERE id=? AND status='processing'
                    """, (datetime.now(timezone.utc).isoformat(), request_id))
                await query.answer("Demo bildirimi yalnızca ilgili müşteriye gönderildi.")
            except Exception:
                logger.exception("Manual request demo notification failed.")
                with db() as con:
                    con.execute("""
                        UPDATE manual_requests SET status='pending'
                        WHERE id=? AND status='processing'
                    """, (request_id,))
                await query.answer("Bildirim gönderilemedi; istek listede bırakıldı.", show_alert=True)
            await show_admin_section(query, context, "manual_requests")
            return

        if data == "admin:home":
            await show_admin_section(query, context, "home")
            return

        if data.startswith("admin:orders:"):
            period = data.rsplit(":", 1)[1]
            if period not in ("today", "7d", "30d", "all"):
                period = "all"
            await show_admin_orders(query, period)
            return

        if data.startswith("admin:stats:"):
            period = data.rsplit(":", 1)[1]
            if period not in ("today", "7d", "30d", "all"):
                period = "all"
            await show_admin_stats(query, period)
            return

        if data.startswith("admin:customer:"):
            try:
                customer_id = int(data.rsplit(":", 1)[1])
            except ValueError:
                await query.answer("Geçersiz müşteri.", show_alert=True)
                return
            await show_admin_customer(query, context, customer_id)
            return

        if data.startswith("admin:message:"):
            try:
                customer_id = int(data.rsplit(":", 1)[1])
            except ValueError:
                await query.answer("Geçersiz müşteri.", show_alert=True)
                return
            with db() as con:
                exists = con.execute(
                    "SELECT 1 FROM users WHERE telegram_id=?", (customer_id,)
                ).fetchone()
            if not exists:
                await query.edit_message_text(
                    "Müşteri bulunamadı.", reply_markup=admin_back()
                )
                return
            context.user_data["admin_stage"] = "customer_message"
            context.user_data["customer_message_target"] = customer_id
            await query.edit_message_text(
                f"✉️ {customer_id} numaralı müşteriye göndereceğin mesajı yaz.\n"
                "En fazla 2000 karakter. İptal için /cancel yaz.",
                reply_markup=admin_back(),
            )
            return

        if data == "admin:coupon:create":
            context.user_data["admin_stage"] = "create_coupon"
            await query.edit_message_text(
                "➕ YENİ GENEL DEMO KUPONU\n\n"
                "Şu formatta gönder: KOD YÜZDE\n"
                "Örnek: HABIB25 25\n\n"
                "Kod 4-24 karakter; yalnızca A-Z, 0-9 ve _ kullan. "
                "İndirim 1-99 arasında olmalı.\n"
                "İptal: /cancel"
            )
            return

        if data == "admin:coupon:history":
            await show_admin_section(query, context, "coupon_history")
            return

        if data == "admin:joke_code":
            await show_admin_section(query, context, "joke_code")
            return

        if data.startswith("admin:coupon:toggle:"):
            code = data[len("admin:coupon:toggle:"):].strip().upper()
            with db() as con:
                row = con.execute("""
                    SELECT active, used_by, user_id, milestone
                    FROM coupons WHERE code=?
                """, (code,)).fetchone()
                if not row or row[1] is not None or row[2] is not None or row[3] is not None:
                    await query.edit_message_text(
                        "Bu kupon bulunamadı veya yönetim için uygun değil.",
                        reply_markup=admin_back(),
                    )
                    return
                new_active = 0 if row[0] else 1
                con.execute(
                    "UPDATE coupons SET active=? WHERE code=? AND used_by IS NULL AND user_id IS NULL",
                    (new_active, code),
                )
            await show_admin_section(query, context, "coupons")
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

        if data == "admin:price" or data.startswith("admin:setprice:"):
            await query.edit_message_text(
                " DEMO modunda gerçek paket fiyatı düzenlenmez.",
                reply_markup=admin_back(),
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

    if data == "coupon:progress":
        count, coupons = coupon_progress(query.from_user.id)
        next_target = next((n for n in (10, 30, 100) if count < n), None)
        progress = f"Uygun alışveriş: {count} (1800 UC ve üzeri)"
        progress += f"\nSonraki ödül: {next_target}. alışveriş" if next_target else "\nTüm ödül hedeflerine ulaştın!"
        if coupons:
            coupon_lines = [
                f"{row[0]} — %{row[1]} — {'Kullanıldı' if row[3] else 'Hazır'}"
                for row in coupons
            ]
            coupon_text = "\n".join(coupon_lines)
        else:
            coupon_text = "Henüz kupon kazanmadın."
        await query.edit_message_text(
            "🎟 KUPONLARIM\n\n" + progress + "\n\n" + coupon_text
            + "\n\nNot: Demo siparişleri ilerlemeye sayılır; gerçek satış değildir.",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("⬅️ Ana menü", callback_data="customer:home")
            ]]),
        )
        return

    if data == "coupon:enter":
        if not context.user_data.get("package") or not context.user_data.get("player_id"):
            await query.edit_message_text("Önce paketini ve PUBG ID'ni seç.")
            return
        context.user_data["stage"] = "coupon"
        await query.edit_message_text(
            tr(context, "coupon_prompt")
        )
        return

    if data == "coupon:remove":
        context.user_data.pop("coupon", None)
        await query.edit_message_text(
            order_summary_text(context), reply_markup=order_summary_keyboard(context)
        )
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
                f"#{r[0]} — {r[1]} UC — DEMO\n"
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
        context.user_data.pop("coupon", None)
        context.user_data.pop("player_id", None)
        context.user_data["terms_accepted"] = False
        await query.edit_message_text(
            f"{tr(context, 'terms_title')}\n\n"
            f"{PACKAGES[amount]}\n"
            " DEMO ONLY\n"
            + "\n"
            + f"{tr(context, 'terms_intro')}",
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
            " DEMO ONLY\n\n"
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
            " DEMO ONLY\n\n"
            f"{tr(context, 'terms_intro')}",
            reply_markup=terms_keyboard(context),
        )
        return

    if data == "terms_continue":
        if not context.user_data.get("terms_accepted"):
            await query.answer(tr(context, "terms_required"), show_alert=True)
            return

        package = context.user_data.get("package")
        if package not in PACKAGES:
            await query.edit_message_text(tr(context, "start_again"))
            return

        context.user_data["stage"] = "player_id"
        await query.edit_message_text(tr(context, "player_id"))
        return

    if data == "payment":
        package = context.user_data.get("package")
        player_id = context.user_data.get("player_id")
        if package not in PACKAGES or not player_id:
            await query.edit_message_text(tr(context, "start_again"))
            return

        coupon = context.user_data.get("coupon")
        discount = int(coupon["percent"]) if coupon else 0
        total = round(get_price(package) * (100 - discount) / 100, 2)
        lang = context.user_data.get("lang", "en")
        total_labels = {
            "en": "Order total",
            "tr": "Sipariş toplamı",
            "ar": "إجمالي الطلب",
            "ku": "Tevahî",
            "ru": "Итого к оплате",
        }
        total_label = total_labels.get(lang, total_labels["en"])
        payment_text = (
            tr(context, "payment") + "\n\n"
            + local_payment_notice(context)
        )
        await query.edit_message_text(
            payment_text,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton(
                    tr(context, "finish"),
                    url=f"https://akbabamuhammedhabib-crypto.github.io/habib-uc-bot/payment.html?lang={lang}"
                )],
                [InlineKeyboardButton(tr(context, "commission_button"), callback_data="commission:info")],
                [InlineKeyboardButton(
                    tr(context, "manual_payment"),
                    callback_data="payment:manual_demo",
                )],
                [InlineKeyboardButton(
                    tr(context, "cancel"), callback_data="cancel"
                )],
            ]),
        )
        return

    if data == "commission:status":
        result = community_post("/api/integration/commission-status", {"telegramId": str(query.from_user.id)})
        state = (result or {}).get("status", "unavailable")
        if state == "approved" and (result or {}).get("referralCode"):
            code = result["referralCode"]
            reply = commission_flow_text(context, "status_approved", code=code, pubg="https://t.me/habib_uc_bot?start=ref_"+code, steam="https://t.me/HABIB_STEAM_KOD_bot?start=ref_"+code)
        else:
            key = {"pending":"status_pending","rejected":"status_rejected","not_found":"status_missing"}.get(state,"status_error")
            reply = commission_flow_text(context,key)
        await query.edit_message_text(reply, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(commission_flow_text(context,"back"), callback_data="commission:info")]]))
        return

    if data == "commission:apply":
        context.user_data["commission_apply"] = True
        await query.edit_message_text(commission_flow_text(context,"apply_prompt"))
        return

    if data == "commission:info":
        lang = context.user_data.get("lang", "en")
        copy = {
    "tr": "🤝 HABIB COMMUNITY — KOMİSYON ORTAKLIĞI\n\nEvde otururken topluluğumuzun büyümesine katkı sağlayarak ek gelir fırsatını keşfetmek ister misin?\n\nBotumuzu veya kanalımızı arkadaşlarınla ve takipçilerinle paylaş. Paylaşım yaptığın anı gösteren ekran kaydını başvuruna ekle; Telegram kullanıcı adın ve Telegram ID'n kayıtta net şekilde görünmeli.\n\nBaşvurun incelenip onaylandığında sana özel bir referans bağlantısı verilir. Bu bağlantıyı Telegram kanalında, grubunda veya diğer sosyal medya hesaplarında paylaşabilirsin. Bağlantı tek kullanımlık değildir; aktif kaldığı sürece tekrar tekrar kullanılabilir.\n\nBağlantın üzerinden gelen müşterilerin uygun, doğrulanmış ve tamamlanmış siparişleri komisyon hesabına yansıtılır. Komisyon, geçerli kurallar ve siparişin net kârı üzerinden hesaplanır. Kazanç garanti edilmez.\n\nDemo aşamasında IBAN veya banka bilgisi istenmez; gerçek ödeme yapılmaz.\n\nGüvenlik: Şifreni, doğrulama kodlarını veya banka giriş bilgilerini kimseyle paylaşma. “Fazla komisyon gönderdik, bir kısmını geri yolla” gibi talepleri doğrulamadan kabul etme.\n\n⚠️ DEMO: Şu anda başvuru, referans takibi, komisyon hesaplama ve ödeme süreçleri test amaçlıdır. Gerçek komisyon veya ödeme yapılmaz.\n\n🌐 HABIB COMMUNITY sitesi:\nhttps://habib-community-secure.onrender.com",
    "en": "🤝 HABIB COMMUNITY — PARTNER PROGRAM\n\nWould you like to help our community grow and explore a potential earning opportunity?\n\nShare our bot or channel with friends and followers. Include an unedited screen recording of your promotion with your Telegram username and Telegram ID clearly visible when applying.\n\nIf your application is reviewed and approved, you will receive a unique referral link. You can share it in Telegram channels, groups, or on social media. The link is reusable and remains active until it is disabled.\n\nEligible, verified and completed orders attributed to your link may qualify for commission. Commission is calculated under the applicable rules and based on net profit. Earnings are not guaranteed.\n\nNo IBAN or banking details are collected during the DEMO; no real payment is made.\n\nSecurity: Never share passwords, verification codes or banking login details. Verify any claim that you were overpaid before taking action.\n\n⚠️ DEMO: Applications, referral tracking, commission calculations and payments are currently for testing only. No real commission or payment is made.\n\n🌐 HABIB COMMUNITY website:\nhttps://habib-community-secure.onrender.com",
    "ru": "🤝 HABIB COMMUNITY — ПАРТНЁРСКАЯ ПРОГРАММА\n\nХотите помочь развитию нашего сообщества и получить возможность дополнительного заработка?\n\nДелитесь нашим ботом или каналом с друзьями и подписчиками. При подаче заявки приложите непрерывную запись экрана, на которой чётко видны ваше имя пользователя Telegram и Telegram ID.\n\nПосле проверки и одобрения заявки вы получите персональную реферальную ссылку. Её можно публиковать в каналах, группах Telegram и социальных сетях. Ссылка многоразовая и действует, пока её не отключат.\n\nПодходящие подтверждённые и завершённые заказы, оформленные по вашей ссылке, могут учитываться для начисления комиссии. Комиссия рассчитывается по действующим правилам и с учётом чистой прибыли. Доход не гарантируется.\n\nНа этапе DEMO IBAN и банковские данные не запрашиваются; реальные выплаты не производятся.\n\nБезопасность: никому не сообщайте пароли, коды подтверждения и данные для входа в банк. Проверяйте любые сообщения о якобы излишне выплаченной комиссии.\n\n⚠️ ДЕМО: Заявки, отслеживание ссылок, расчёт комиссий и выплаты пока используются только для тестирования. Реальные комиссии и выплаты не производятся.\n\n🌐 Сайт HABIB COMMUNITY:\nhttps://habib-community-secure.onrender.com",
    "ar": "🤝 HABIB COMMUNITY — برنامج الشركاء\n\nهل ترغب في المساهمة في نمو مجتمعنا والتعرّف على فرصة محتملة لتحقيق دخل إضافي؟\n\nشارك البوت أو القناة مع أصدقائك ومتابعيك. أرفق عند التقديم تسجيل شاشة متواصلاً يظهر بوضوح اسم مستخدم Telegram ورقم Telegram ID الخاص بك.\n\nبعد مراجعة طلبك والموافقة عليه، ستحصل على رابط إحالة خاص بك. يمكنك نشره في قنوات ومجموعات Telegram أو على وسائل التواصل الاجتماعي. الرابط قابل للاستخدام المتكرر ويظل فعالاً حتى يتم تعطيله.\n\nقد تُحتسب الطلبات المؤهلة والمكتملة والمتحقق منها عبر رابطك ضمن العمولة. تُحسب العمولة وفق القواعد المعمول بها وبناءً على صافي الربح. لا يوجد ضمان لتحقيق الأرباح.\n\nفي مرحلة DEMO لا نطلب رقم IBAN أو أي بيانات مصرفية، ولا تتم أي مدفوعات حقيقية.\n\nالأمان: لا تشارك كلمات المرور أو رموز التحقق أو بيانات الدخول المصرفية. تحقق من أي ادعاء بإرسال عمولة زائدة قبل اتخاذ أي إجراء.\n\n⚠️ تجريبي: الطلبات وتتبع الإحالات وحساب العمولات والمدفوعات مخصصة للاختبار حالياً. لا تُدفع عمولات أو مبالغ حقيقية.\n\n🌐 موقع HABIB COMMUNITY:\nhttps://habib-community-secure.onrender.com",
    "ku": "🤝 HABIB COMMUNITY — BERNAMEYA HEVKARÎ\n\nDixwazî alîkariya me bikî ku civaka me mezin bibe û derfeteke dahata zêde nas bikî?\n\nBot an kanala me bi heval û şopînerên xwe re parve bike. Dema serlêdanê tomarê ekranê ya bê qutkirin pêşkêş bike; navê te yê Telegramê û Telegram ID divê eşkere xuya bin.\n\nPiştî vekolîn û pejirandina serlêdana te, girêdaneke taybet a referansê werdigî. Tu dikarî wê di kanal, komên Telegramê an torên civakî de parve bikî. Girêdanê gelek caran dikarî bikar bînî; heta ku neyê girtin çalak dimîne.\n\nFermanên guncaw, piştrastkirî û temamkirî yên ku bi girêdana te tên dikarin ji bo komîsyonê bên hesibandin. Komîsyon li gorî rêgezên derbasdar û qezenca paqij tê hesibandin. Dahat nayê garantîkirin.\n\nDi qonaxa DEMO de IBAN an agahiyên bankê nayên xwestin; dravdana rastîn tune ye.\n\nEwlehî: Şîfre, kodên piştrastkirinê an agahiyên têketina bankê bi kesî re parve neke. Berî ku li ser daxwazên “komîsyona zêde şandin” tevbigere, wan piştrast bike.\n\n⚠️ DEMO: Serlêdan, şopandina referansê, hesabkirina komîsyonê û dravdan niha tenê ji bo ceribandinê ne. Komîsyon an dravdana rastîn tune ye.\n\n🌐 Malpera HABIB COMMUNITY:\nhttps://habib-community-secure.onrender.com"
}
        await query.edit_message_text(
            copy.get(lang, copy["en"]),
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(commission_flow_text(context, "apply_button"), callback_data="commission:apply")],
                [InlineKeyboardButton(commission_flow_text(context, "status_button"), callback_data="commission:status")],[InlineKeyboardButton(tr(context, "back"), callback_data="payment")]]),
        )
        return

    if data == "payment:manual_demo":
        package = context.user_data.get("package")
        player_id = context.user_data.get("player_id")
        if package not in PACKAGES or not player_id:
            await query.edit_message_text(tr(context, "start_again"))
            return
        coupon = context.user_data.get("coupon")
        discount = int(coupon["percent"]) if coupon else 0
        total = round(get_price(package) * (100 - discount) / 100, 2)
        now = datetime.now(timezone.utc).isoformat()
        user = query.from_user
        with db() as con:
            cur = con.execute("""
                INSERT INTO manual_requests(
                    telegram_id, username, full_name, player_id,
                    package, price, status, created_at
                ) VALUES(?, ?, ?, ?, ?, ?, 'pending', ?)
            """, (
                user.id, user.username or "", user.full_name or "",
                player_id, package, total, now,
            ))
            request_id = cur.lastrowid
        lang = context.user_data.get("lang", "en")
        context.user_data.clear()
        context.user_data["lang"] = lang
        await query.edit_message_text(
            tr(
                context,
                "manual_request_saved",
                request_id=request_id,
                player_id=player_id,
                package=PACKAGES.get(package, package),
            )
        )
        # Notify only the owner; use the language selected by the customer.
        owner_admin_id = 8584344458
        request_lang = context.user_data.get("lang", "en")
        admin_notice_templates = {
            "tr": (
                "📋 YENİ DEMO İSTEĞİ\\n\\nİstek: #{request_id}\\n"
                "Müşteri: {customer} (@{username})\\nTelegram ID: {telegram_id}\\n"
                "PUBG ID: {player_id}\\nPaket: {package} | DEMO\\n\\n"
                "İstek Listesi bölümünden görüntüleyebilirsin."
            ),
            "en": (
                "📋 NEW DEMO REQUEST\\n\\nRequest: #{request_id}\\n"
                "Customer: {customer} (@{username})\\nTelegram ID: {telegram_id}\\n"
                "PUBG ID: {player_id}\\nPackage: {package} | DEMO\\n\\n"
                "You can view it in the Request List section."
            ),
            "ru": (
                "📋 НОВАЯ ДЕМО-ЗАЯВКА\\n\\nЗаявка: #{request_id}\\n"
                "Клиент: {customer} (@{username})\\nTelegram ID: {telegram_id}\\n"
                "ID PUBG: {player_id}\\nПакет: {package} | ДЕМО\\n\\n"
                "Заявку можно посмотреть в разделе «Список заявок»."
            ),
            "ar": (
                "📋 طلب تجريبي جديد\\n\\nرقم الطلب: #{request_id}\\n"
                "العميل: {customer} (@{username})\\nمعرّف تيليجرام: {telegram_id}\\n"
                "معرّف PUBG: {player_id}\\nالباقة: {package} | تجريبي\\n\\n"
                "يمكنك عرض الطلب في قسم قائمة الطلبات."
            ),
            "ku": (
                "📋 DAWAZA DEMO YA NÛ\\n\\nDaxwaz: #{request_id}\\n"
                "Mişterî: {customer} (@{username})\\nNasnameya Telegram: {telegram_id}\\n"
                "Nasnameya PUBG: {player_id}\\nPakêt: {package} | DEMO\\n\\n"
                "Tu dikarî wê di beşa Lîsteya Daxwazan de bibînî."
            ),
        }
        notice_template = admin_notice_templates.get(
            request_lang, admin_notice_templates["en"]
        )
        try:
            await context.bot.send_message(
                chat_id=owner_admin_id,
                text=notice_template.format(
                    request_id=request_id,
                    customer=user.full_name or "—",
                    username=user.username or "—",
                    telegram_id=user.id,
                    player_id=player_id,
                    package=PACKAGES.get(package, package),
                ),
            )
        except Exception:
            logger.warning("Could not notify the owner about a demo request.")
        return

    if data == "finish_demo":
        package = context.user_data.get("package")
        player_id = context.user_data.get("player_id")

        if package not in PACKAGES or not player_id:
            await query.edit_message_text(tr(context, "start_again"))
            return

        coupon = context.user_data.get("coupon")
        try:
            order_id, final_price, rewards = save_order(
                query.from_user, player_id, package,
                coupon_code=coupon["code"] if coupon else None,
                discount_percent=coupon["percent"] if coupon else 0,
            )
        except ValueError as exc:
            context.user_data.pop("coupon", None)
            await query.edit_message_text(
                f"{exc}\n\n{order_summary_text(context)}",
                reply_markup=order_summary_keyboard(context),
            )
            return
        lang = context.user_data.get("lang", "en")
        context.user_data.clear()
        context.user_data["lang"] = lang

        await query.message.reply_text(tr(context, "card_notice"))
        mini_app_keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton(
                tr(context, "mini_app"),
                web_app=WebAppInfo(
                    url=f"https://akbabamuhammedhabib-crypto.github.io/habib-uc-bot/miniapp.html?source=uc&lang={context.user_data.get('lang', 'tr')}"
                ),
            )
        ]])
        if False:
            await query.edit_message_text(
                "🎭 ŞAKA DEMOSU TAMAMLANDI!\n\n"
                "Bu paket yalnızca DEMO içindir.\n"
                "Bu yalnızca testtir; gerçek UC gönderilmedi ve ödeme alınmadı.",
                reply_markup=mini_app_keyboard,
            )
        else:
            await query.edit_message_text(
                tr(context, "demo_done", order_id=order_id)
                + "\nDemo toplamı gösterilmez.",
                reply_markup=mini_app_keyboard,
            )
        for code, percent, milestone in rewards:
            try:
                await context.bot.send_message(
                    chat_id=query.from_user.id,
                    text=f"🎉 Tebrikler! {milestone} uygun alışveriş hedefine ulaştın. "
                         f"Yeni kuponun: {code} (%{percent}). Tek kullanımlık ve hesabına özeldir."
                )
            except Exception:
                logger.exception("Coupon reward notification failed.")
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

async def commission_proof(update, context):
    if not context.user_data.get("commission_apply"):
        return
    message = update.effective_message
    user = update.effective_user
    if not user or not message:
        return
    video = message.video
    document = message.document
    if video:
        file_id, kind = video.file_id, "video"
    elif document and (document.mime_type or "").startswith("video/"):
        file_id, kind = document.file_id, "document"
    else:
        await message.reply_text(commission_flow_text(context, "video_error"))
        return
    if not ADMIN_IDS:
        await message.reply_text(commission_flow_text(context, "admin_missing"))
        return
    result = community_post("/api/integration/commission-application", {
        "telegramId": str(user.id),
        "username": user.username or "",
        "applicantName": user.full_name or user.first_name or "Telegram kullanıcısı",
        "service": "pubg_mobile",
        "proofFileId": file_id,
        "proofKind": kind,
        "proofMessageId": message.message_id,
    })
    if not result or not result.get("applicationId"):
        await message.reply_text(commission_flow_text(context, "save_error"))
        return
    proof_uploaded = False
    try:
        telegram_file = await context.bot.get_file(file_id)
        proof_bytes = bytes(await telegram_file.download_as_bytearray())
        if 0 < len(proof_bytes) <= 18 * 1024 * 1024:
            upload_result = community_post("/api/integration/commission-proof", {
                "applicationId": str(result["applicationId"]),
                "proofData": base64.b64encode(proof_bytes).decode("ascii"),
                "mimeType": (video.mime_type if video else document.mime_type or "video/mp4"),
                "fileName": (getattr(video, "file_name", None) if video else (document.file_name or "screen-recording.mp4")),
            })
            proof_uploaded = bool(upload_result and upload_result.get("ok"))
        else:
            logger.warning("Commission proof file exceeds the 18 MB site upload limit.")
    except Exception as exc:
        logger.warning("Commission proof upload failed: %s", type(exc).__name__)
    context.user_data.pop("commission_apply", None)
    delivered = True
    for admin_id in ADMIN_IDS:
        try:
            await context.bot.copy_message(chat_id=admin_id, from_chat_id=message.chat_id, message_id=message.message_id)
            await context.bot.send_message(
                chat_id=admin_id,
                text=f"📝 YENİ KOMİSYON ORTAKLIĞI BAŞVURUSU (DEMO)\nBaşvuru: #{result['applicationId']}\nAd: {user.full_name or user.first_name}\nTelegram: @{user.username or 'yok'}\nTelegram ID: {user.id}\nHizmet: PUBG Mobile\nYönetim panelinden inceleyin."
            )
        except Exception:
            delivered = False
            logger.warning("Could not forward commission application evidence to an admin.")
    await message.reply_text(
        commission_flow_text(context, "saved", id=result["applicationId"]) +
        (commission_flow_text(context, "forwarded") if delivered else commission_flow_text(context, "forward_error")) +
        (commission_flow_text(context, "site_uploaded") if proof_uploaded else commission_flow_text(context, "site_failed")) +
        commission_flow_text(context, "review")
    )


async def text_handler(update, context):
    message = update.effective_message
    user = update.effective_user
    text = (message.text or "").strip()

    if context.user_data.get("commission_apply"):
        await message.reply_text(commission_flow_text(context, "text_guard"))
        return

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

        if admin_stage == "create_coupon":
            import re
            parts = text.split()
            if len(parts) != 2:
                await message.reply_text(
                    "Format hatalı. Örnek: HABIB25 25"
                )
                return
            code, percent_text = parts[0].upper(), parts[1]
            if (
                not re.fullmatch(r"[A-Z0-9_]{4,24}", code)
                or code == "5000UCHEDIYESI"
                or not percent_text.isdigit()
                or not 1 <= int(percent_text) <= 99
            ):
                await message.reply_text(
                    "Kod 4-24 karakter A-Z/0-9/_ olmalı; indirim 1-99 arasında olmalı."
                )
                return
            with db() as con:
                exists = con.execute(
                    "SELECT 1 FROM coupons WHERE code=?", (code,)
                ).fetchone()
                if exists:
                    await message.reply_text("Bu kod zaten kayıtlı. Başka bir kod dene.")
                    return
                con.execute("""
                    INSERT INTO coupons(
                        code, percent, active, created_at, user_id, milestone
                    ) VALUES(?, ?, 1, ?, NULL, NULL)
                """, (
                    code, int(percent_text),
                    datetime.now(timezone.utc).isoformat(),
                ))
            context.user_data.pop("admin_stage", None)
            await message.reply_text(
                f"✅ Demo kuponu oluşturuldu.\nKod: {code}\n"
                f"İndirim: %{int(percent_text)}\nDurum: Aktif\n"
                "Kupon yönetimi ekranından kapatıp yeniden açabilirsin. "
                "Gerçek ödeme/UC işlemi değildir."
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

        if admin_stage == "customer_message":
            target_id = context.user_data.get("customer_message_target")
            if not text or len(text) > 2000:
                await message.reply_text(
                    "Mesaj boş olamaz ve en fazla 2000 karakter olabilir."
                )
                return
            try:
                await context.bot.send_message(
                    chat_id=target_id,
                    text="💬 HABIB UC YÖNETİCİ MESAJI\n\n" + text,
                )
                await message.reply_text(
                    f"✅ Mesaj müşteriye gönderildi. Telegram ID: {target_id}"
                )
            except Exception:
                logger.exception("Direct customer message failed.")
                await message.reply_text(
                    "❌ Mesaj gönderilemedi. Müşteri botu başlatmamış veya botu engellemiş olabilir."
                )
            context.user_data.pop("admin_stage", None)
            context.user_data.pop("customer_message_target", None)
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

    if stage == "coupon":
        context.user_data.pop("stage", None)
        found = validate_coupon(text, user.id)
        if not found:
            await message.reply_text(
                tr(context, "coupon_invalid")
            )
            context.user_data["stage"] = "coupon"
            return
        if found.get("unlimited_demo"):
            context.user_data["pending_joke_code_user"] = {
                "telegram_id": user.id,
                "username": user.username,
                "full_name": user.full_name or "",
            }
            await message.reply_text(
                "🎭 Şaka kodunu kullanmadan önce bilgilendirme:\n\n"
                "Onaylarsan Telegram kullanıcı adın (yoksa görünen adın) ve kullanım tarihin, "
                "yalnızca bot yöneticisinin ŞAKA KODU bölümünde listelenir. "
                "Bu kayıt gerçek ödeme veya UC teslimatı anlamına gelmez.\n\n"
                "Listeye eklenmeyi kabul ediyor musun?",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("✅ Kabul et ve uygula", callback_data="joke:confirm"),
                    InlineKeyboardButton("❌ Hayır", callback_data="joke:decline"),
                ]]),
            )
        else:
            context.user_data["coupon"] = found
            await message.reply_text(
                "✅ Kupon uygulandı!\n\n" + order_summary_text(context),
                reply_markup=order_summary_keyboard(context),
            )
        return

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
            order_summary_text(context),
            reply_markup=order_summary_keyboard(context),
        )
        return

    await message.reply_text(tr(context, "start_again"))


# =====================================================
# HATA YÖNETİMİ
# =====================================================

async def error_handler(update, context):
    # Avoid logging full exception payloads that may contain request details.
    logger.error(
        "Bot update failed (%s).",
        type(context.error).__name__ if context.error else "UnknownError",
    )


# =====================================================
# BAŞLAT
# =====================================================

def main():
    token = os.environ.get("BOT_TOKEN", "").strip()
    render_url = os.environ.get(
        "RENDER_EXTERNAL_URL", ""
    ).strip().rstrip("/")
    port = int(os.environ.get("PORT", "10000"))

    if not token:
        raise RuntimeError("BOT_TOKEN is not configured.")
    if not ADMIN_IDS:
        logger.warning("ADMIN_IDS is not configured; admin-only features are disabled.")
    if not render_url.startswith("https://"):
        raise RuntimeError("RENDER_EXTERNAL_URL is missing or is not HTTPS.")

    # Back up the existing database before schema initialization/migrations.
    backup_database()
    init_db()
    migrate_legacy_sqlite()

    webhook_path = "habib-telegram-webhook"
    webhook_url = f"{render_url}/{webhook_path}"

    application = (
        Application.builder()
        .token(token)
        .post_init(application_post_init)
        .post_shutdown(application_post_shutdown)
        .build()
    )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("admin", admin_panel))
    application.add_handler(CommandHandler("admin8584344458", admin_panel))
    application.add_handler(CommandHandler("cancel", cancel))

    application.add_handler(CallbackQueryHandler(callback_handler))
    application.add_handler(MessageHandler(filters.VIDEO | filters.Document.VIDEO, commission_proof))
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
