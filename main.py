import os
import sqlite3
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from flask import Flask
from threading import Thread

# التوكن الجديد الخاص بك
TOKEN = "8796360227:AAFtzLmHGOcUqDFZznzphmvq3euoKdI6vag"

# إعداد خادم فلاسك للحفاظ على البوت نشطاً على Render
app = Flask('')

@app.route('/')
def home():
    return "Bot is alive and running!"

def run_flask():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run_flask)
    t.start()

# تهيئة قاعدة البيانات SQLite
def init_db():
    conn = sqlite3.connect("guild_game.db")
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS players (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            job TEXT,
            hp INTEGER,
            gold INTEGER DEFAULT 500
        )
    ''')
    conn.commit()
    conn.close()

# دالة التسجيل مع منع التكرار
def register_player(user_id, username, chosen_job):
    conn = sqlite3.connect("guild_game.db")
    cursor = conn.cursor()
    
    # التحقق هل المستخدم مسجل مسبقاً
    cursor.execute("SELECT user_id FROM players WHERE user_id = ?", (user_id,))
    if cursor.fetchone():
        conn.close()
        return "⚠️ أنت مسجل بالفعل مسبقاً! لا يمكنك التسجيل مرة أخرى."

    # إذا لم يكن مسجلاً، نقوم بإضافته
    cursor.execute("INSERT INTO players (user_id, username, job, hp) VALUES (?, ?, ?, ?)", 
                   (user_id, username, chosen_job, 200))
    conn.commit()
    conn.close()
    return f"🎉 مبروك يا {username}! تم تسجيلك بنجاح برتبة ({chosen_job}) ومنحت 500 قطعة ذهبية كبداية."

# أمر البداية /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بك في النقابة!\n"
        "اختر مهنتك الأساسية بإرسال إسم المهنة:\n"
        "- مغامر (سيف حديدي، 200 صحة)\n"
        "- ساحر (عصى سحرية، 120 صحة)\n"
        "- قناص (قوس وأسهم، 150 صحة)"
    )

# استقبال الرسائل واختيار المهنة والتسجيل
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    user = update.message.from_user
    
    valid_jobs = ["مغامر", "ساحر", "قناص"]
    
    if text in valid_jobs:
        result_message = register_player(user.id, user.first_name, text)
        await update.message.reply_text(result_message)
    else:
        await update.message.reply_text("الرجاء اختيار إحدى المهن المتاحة بالرد بـ: مغامر، ساحر، أو قناص.")

def main():
    init_db()
    keep_alive()  # تشغيل خادم الويب الخفي
    
    # بناء تطبيق البوت
    application = Application.builder().token(TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("نظام قاعدة البيانات والتسجيل يعمل بنجاح وثبات تام...")
    application.run_polling()

if __name__ == "__main__":
    main()
