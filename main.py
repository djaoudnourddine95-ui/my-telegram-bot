import os
import sqlite3
from flask import Flask
from threading import Thread
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters

# --- 1. خادم Flask للحفاظ على عمل البوت على Render ---
app = Flask('')

@app.route('/')
def home():
    return "سيرفر النقابة يعمل بنجاح!"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()

# --- 2. إدارة قاعدة البيانات (Database) ---
DB_NAME = "guild_game.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    # جدول اللاعبين الأساسي لحفظ كل التفاصيل بدقة
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS players (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            job TEXT,
            hp INTEGER,
            max_hp INTEGER,
            damage INTEGER,
            gold INTEGER DEFAULT 500,
            armor TEXT DEFAULT 'درع جلدي',
            defense_bonus INTEGER DEFAULT 15,
            weapon TEXT,
            exp INTEGER DEFAULT 0,
            rank TEXT DEFAULT 'D',
            last_quest_time REAL DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

def get_player(user_id):
    """جلب بيانات اللاعب من قاعدة البيانات"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM players WHERE user_id = ?", (user_id,))
    player = cursor.fetchone()
    conn.close()
    return player

def register_player(user_id, username, chosen_job):
    """تسجيل لاعب جديد أو التحقق منه"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # تحديد الإحصائيات حسب المهنة
    if chosen_job == "مغامر":
        weapon = "سيف حديدي"
        damage = 12
        hp = 200
    elif chosen_job == "ساحر":
        weapon = "عصى سحرية"
        damage = 25
        hp = 120
    elif chosen_job == "قناص":
        weapon = "قوس وأسهم"
        damage = 20
        hp = 150
    else:
        conn.close()
        return "مهنة غير صالحة!"

    # التحقق هل اللاعب مسجل مسبقاً؟
    cursor.execute("SELECT user_id FROM players WHERE user_id = ?", (user_id,))
    exists = cursor.fetchone()
    
    if exists is None:
        # إدخال اللاعب لأول مرة مع مكافأة البداية 500 ذهبة
        cursor.execute('''
            INSERT INTO players (user_id, username, job, hp, max_hp, damage, gold, weapon, exp, rank, last_quest_time)
            VALUES (?, ?, ?, ?, ?, ?, 500, ?, 0, 'D', 0)
        ''', (user_id, username, chosen_job, hp, hp, damage, weapon))
        conn.commit()
        conn.close()
        return f"🎉 أهلاً بك في النقابة يا {username}!\nتم تسجيلك برتبة **D** مهنتك ({chosen_job}) ومُنحت 500 قطعة ذهبية كبداية."
    else:
        conn.close()
        return f"⚠️ أنت مسجل بالفعل مسبقاً يا {username}! لا داعي للتسجيل مرة أخرى."

# --- 3. أوامر وبوت تيليجرام ---
JOBS = ["مغامر", "ساحر", "قناص"]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("مرحباً بك في عالم المغامرة! اكتب **تسجيل** لاختيار مهنتك والبدء.")

async def register_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    # التحقق الفوري هل اللاعب مسجل؟
    player = get_player(user.id)
    if player:
        # player[1] هو الاسم، player[2] هي المهنة
        await update.message.reply_text(f"أنت مسجل بالفعل يا {player[1]} ومهنتك هي ({player[2]}). لا يمكنك التسجيل مرتين!")
        return

    keyboard = [[job] for job in JOBS]
    reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
    await update.message.reply_text(
        "اختر مهنتك الأساسية في النقابة:\n"
        "- مغامر (سيف حديدي، 200 صحة)\n"
        "- ساحر (عصى سحرية، 120 صحة)\n"
        "- قناص (قوس وأسهم، 150 صحة)",
        reply_markup=reply_markup
    )

async def handle_job_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_choice = update.message.text
    user = update.effective_user
    
    if user_choice in JOBS:
        result = register_player(user.id, user.first_name, user_choice)
        await update.message.reply_text(result, reply_markup=ReplyKeyboardRemove())
    else:
        await update.message.reply_text("يرجى اختيار مهنة صحيحة من الأزرار الظاهرة.")

if __name__ == '__main__':
    init_db()  # إنشاء قاعدة البيانات عند تشغيل السيرفر
    keep_alive() # تشغيل سيرفر الـ Web
    
    TOKEN = "8796360227:AAE5C31zWHti_V_0TJ5lX3vZVKFBuIlMIps"
    
    application = ApplicationBuilder().token(TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.Text(["تسجيل"]), register_menu))
    application.add_handler(MessageHandler(filters.Text(JOBS), handle_job_choice))

    print("نظام قاعدة البيانات والتسجيل يعمل بنجاح وثبات تام...")
    application.run_polling()
