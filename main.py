import os
import sqlite3
from threading import Thread
from flask import Flask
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

# --- 2. قسم البيانات (Database) ---
DB_NAME = "guild_game.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS players (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            job TEXT,
            hp INTEGER,
            max_hp INTEGER,
            damage INTEGER,
            gold INTEGER DEFAULT 500,
            armor TEXT DEFAULT 'درع جلدي (حذاء، سروال، صدرية)',
            defense_bonus INTEGER DEFAULT 15,
            weapon TEXT,
            pet TEXT DEFAULT 'بدون حيوان أليف',
            potions INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

def register_or_update_player(user_id, username, chosen_job):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("SELECT job, gold FROM players WHERE user_id = ?", (user_id,))
    player = cursor.fetchone()
    
    # تحديد الإحصائيات حسب اختيارك الدقيق
    if chosen_job == "مغامر":
        weapon = "سيف حديدي"
        damage = 12
        hp = 200
    elif chosen_job == "ساحر":
        weapon = "عصى سحرية تتحكم بالبرق"
        damage = 25
        hp = 120
    elif chosen_job == "قناص":
        weapon = "قوس وأسهم"
        damage = 20
        hp = 150
    else:
        conn.close()
        return "مهنة غير صالحة!"

    if player is None:
        cursor.execute('''
            INSERT INTO players (user_id, username, job, hp, max_hp, damage, gold, armor, defense_bonus, weapon, pet, potions)
            VALUES (?, ?, ?, ?, ?, ?, 500, 'درع جلدي (حذاء، سروال، صدرية)', 15, ?, 'بدون حيوان أليف', 0)
        ''', (user_id, username, chosen_job, hp, hp, damage, weapon))
        message = (f"أحسنت الاختيار يا {chosen_job} 🛡️\n"
                   f"تم منحك 500 قطعة ذهبية، درع جلدي، وسلاحك الأساسي!")
    else:
        current_job, current_gold = player
        if current_job == chosen_job:
            message = f"أنت مسجل بالفعل بهذه المهنة يا {username}!"
        else:
            if current_gold >= 50000:
                new_gold = current_gold - 50000
                cursor.execute('''
                    UPDATE players 
                    SET job = ?, hp = ?, max_hp = ?, damage = ?, weapon = ?, gold = ?, 
                        armor = 'درع جلدي (حذاء، سروال، صدرية)', defense_bonus = 15, pet = 'بدون حيوان أليف', potions = 0
                    WHERE user_id = ?
                ''', (chosen_job, hp, hp, damage, weapon, new_gold, user_id))
                message = f"تم تغيير مهنتك إلى {chosen_job}! خصم 50,000 ذهبة وتمت إعادة تعيين أغراضك القديمة."
            else:
                message = f"لا تملك ما يكفي من الذهب لتغيير مهنتك! تحتاج إلى 50,000 ذهبة (رصيدك الحالي: {current_gold})."

    conn.commit()
    conn.close()
    return message

def get_player_profile(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT username, job, hp, damage, gold, armor, defense_bonus, weapon, pet, potions FROM players WHERE user_id = ?", (user_id,))
    data = cursor.fetchone()
    conn.close()
    return data

# --- 3. قسم الردود وأوامر البوت ---
JOBS = ["مغامر", "ساحر", "قناص"]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("مرحباً بك في عالم المغامرة! اكتب **تسجيل** لاختيار مهنتك والبدء.")

async def register_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[job] for job in JOBS]
    reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
    await update.message.reply_text(
        "مرحباً بك في نقابة المغامرين، ماذا تريد أن تصبح؟\n"
        "- مغامر (سيف حديدي، 200 صحة)\n"
        "- ساحر (عصى سحرية للبرق، 120 صحة)\n"
        "- قناص (قوس وأسهم، 150 صحة)",
        reply_markup=reply_markup
    )

async def handle_job_choice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_choice = update.message.text
    user = update.effective_user
    
    if user_choice in JOBS:
        result_message = register_or_update_player(user.id, user.first_name, user_choice)
        await update.message.reply_text(result_message, reply_markup=ReplyKeyboardRemove())
    else:
        await update.message.reply_text("يرجى اختيار مهنة صحيحة من الأزرار.")

async def profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    data = get_player_profile(user.id)
    
    if data:
        username, job, hp, damage, gold, armor, defense_bonus, weapon, pet, potions = data
        await update.message.reply_text(
            f"📜 **بطاقة شخصيتك:**\n"
            f"👤 الاسم: {username}\n"
            f"⚔️ المهنة: {job}\n"
            f"❤️ نقاط الصحة (HP): {hp}\n"
            f"🗡️ السلاح: {weapon} (دمج: {damage})\n"
            f"🛡️ الدرع: {armor} (دفاع: {defense_bonus}%)\n"
            f"🪙 الذهب: {gold} ذهبة\n"
            f"🐾 الحيوان الأليف: {pet}\n"
            f"🧪 مشروبات العلاج: {potions}"
        )
    else:
        await update.message.reply_text("أنت غير مسجل في النقابة بعد! اكتب **تسجيل** للبدء.")

if __name__ == '__main__':
    init_db()
    keep_alive()
    
    # التوكن الخاص بك مفعل هنا
    TOKEN = "8796360227:AAE5C31zWHti_V_0TJ5lX3vZVKFBuIlMIps"
    
    application = ApplicationBuilder().token(TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("profile", profile_command))
    application.add_handler(MessageHandler(filters.Text(["تسجيل"]), register_menu))
    application.add_handler(MessageHandler(filters.Text(JOBS), handle_job_choice))

    print("البوت يعمل بكامل تفاصيل المهن وقاعدة البيانات...")
    application.run_polling()
