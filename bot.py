# وارد کردن کتابخانه‌های لازم
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.constants import ParseMode
import datetime
import pytz
import jdatetime
import asyncio
import os
import json

# --- بخش تنظیمات ---
# اطلاعات محرمانه از متغیرهای محیطی خوانده می‌شوند
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
GOOGLE_SHEET_NAME = "What_We_Sell_(Telegram)"
CHANNEL_ID = "@CartChin"

# --- مرکز کنترل محصولات ---
# دیکشنری کانفیگ از متغیر محیطی خوانده و به پایتون تبدیل می‌شود
PRODUCT_CONFIG_JSON = os.environ.get("PRODUCT_CONFIG_JSON")
PRODUCT_CONFIG = json.loads(PRODUCT_CONFIG_JSON) if PRODUCT_CONFIG_JSON else {}


def connect_to_google_sheets():
    try:
        creds_json_str = os.environ.get('GOOGLE_CREDENTIALS_JSON')
        creds_dict = json.loads(creds_json_str)

        scope = ["https://spreadsheets.google.com/feeds", 'https://www.googleapis.com/auth/spreadsheets',
                 "https://www.googleapis.com/auth/drive.file", "https://www.googleapis.com/auth/drive"]
        
        creds = ServiceAccountCredentials.from_json_keyfile_dict(creds_dict, scope)
        client = gspread.authorize(creds)
        sheet = client.open(GOOGLE_SHEET_NAME).sheet1
        print("✅ با موفقیت به گوگل شیت متصل شد.")
        return sheet.get_all_records()
    except Exception as e:
        print(f"❌ خطا در اتصال به گوگل شیت: {e}")
        return None

async def update_prices(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⏳ دریافت اطلاعات از گوگل شیت...")
    records = connect_to_google_sheets()
    if not records:
        await update.message.reply_text("❌ نتوانستم به گوگل شیت متصل شوم.")
        return

    grouped_prices = {}
    for row in records:
        placeholder = str(row.get("Placeholder", "")).strip()
        if not placeholder or '_' not in placeholder:
            continue
        prefix = placeholder.split('_')[0]
        if prefix in PRODUCT_CONFIG:
            if prefix not in grouped_prices:
                grouped_prices[prefix] = {}
            price = f"{int(row.get('قیمت نهایی', 0)):,}"
            grouped_prices[prefix][placeholder] = price

    await update.message.reply_text(f"🔍 {len(grouped_prices)} گروه محصول برای به‌روزرسانی پیدا شد. شروع عملیات...")

    updated_count = 0
    for prefix, config in PRODUCT_CONFIG.items():
        if prefix not in grouped_prices:
            continue
        try:
            price_data = grouped_prices[prefix]
            template = config["template"]
            message_ids = [int(m_id.strip()) for m_id in config["message_ids"].split(',')]
            
            tehran_tz = pytz.timezone("Asia/Tehran")
            now_jalali = jdatetime.datetime.now(tehran_tz).strftime("%Y/%m/%d")
            price_data['update_date'] = now_jalali
            
            new_text = template.format_map(price_data)

            for msg_id in message_ids:
                await context.bot.edit_message_caption(
                    chat_id=CHANNEL_ID,
                    message_id=msg_id,
                    caption=new_text,
                    parse_mode=ParseMode.HTML
                )
                print(f"✅ پیام گروه '{prefix}' با آیدی {msg_id} با موفقیت به‌روز شد.")
                updated_count += 1
                await asyncio.sleep(1)
        except Exception as e:
            error_text = f"❌ خطا در ویرایش پیام‌های گروه '{prefix}': {e}"
            print(error_text)
            await update.message.reply_text(error_text)
    
    await update.message.reply_text(f"🎉 عملیات تمام شد! {updated_count} پیام با موفقیت ویرایش شد.")

def main():
    if not TELEGRAM_BOT_TOKEN:
        print("❌ توکن تلگرام در متغیرهای محیطی تعریف نشده است!")
        return
        
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    application.add_handler(CommandHandler("update", update_prices))
    print("🚀 ربات روشن شد و منتظر دستور است...")
    application.run_polling()

if __name__ == '__main__':
    main()