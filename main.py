import os
import sqlite3
import random
import time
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
            potions INTEGER DEFAULT 0,
            hunting_balls INTEGER DEFAULT 0,
            hunting_blueprints INTEGER DEFAULT 0,
            creature_detector INTEGER DEFAULT 0,
            exp INTEGER DEFAULT 0,
            rank TEXT DEFAULT 'D',
            last_quest_time REAL DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

def register_or_update_player(user_id, username, chosen_job):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("SELECT job, gold FROM players WHERE user_id = ?", (user_id,))
    player = cursor.fetchone()
    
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
            INSERT INTO players (user_id, username, job, hp, max_hp, damage, gold, armor, defense_bonus, weapon, pet, potions, hunting_balls, hunting_blueprints, creature_detector, exp, rank)
            VALUES (?, ?, ?, ?, ?, ?, 500, 'درع جلدي (حذاء، سروال، صدرية)', 15, ?, 'بدون حيوان أليف', 0, 0, 0, 0, 0, 'D')
        ''', (user_id, username, chosen_job, hp, hp, damage, weapon))
        message = f"أحسنت الاختيار يا {chosen_job} 🛡️\nتم منحك 500 قطعة ذهبية ودرعك الجلدي ومستواك D!"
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
                        armor = 'درع جلدي (حذاء، سروال، صدرية)', defense_bonus = 15, pet = 'بدون حيوان أليف', potions = 0, hunting_balls = 0, hunting_blueprints = 0, creature_detector = 0, exp = 0, rank = 'D'
                    WHERE user_id = ?
                ''', (chosen_job, hp, hp, damage, weapon, new_gold, user_id))
                message = f"تم تغيير مهنتك إلى {chosen_job}! خصم 50,000 ذهبة وتمت إعادة تعيين أغراضك ورتبتك إلى D."
            else:
                message = f"لا تملك ما يكفي من الذهب لتغيير مهنتك! تحتاج إلى 50,000 ذهبة (رصيدك الحالي: {current_gold})."

    conn.commit()
    conn.close()
    return message

def get_player_profile(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT username, job, hp, damage, gold, armor, defense_bonus, weapon, pet, potions, hunting_balls, hunting_blueprints, creature_detector, exp, rank FROM players WHERE user_id = ?", (user_id,))
    data = cursor.fetchone()
    conn.close()
    return data

# --- 3. نظام المهام والرتب ---
QUESTS_DATABASE = {
    "D": [
        {"name": "قطف أعشاب الفراولة البرية الطبية", "gold": (20, 35), "exp": (15, 30)},
        {"name": "مساعدة العجوز مارثا في حقل القمح", "gold": (25, 40), "exp": (20, 35)},
        {"name": "البحث عن قطة القرية الضائعة في الغابة", "gold": (20, 30), "exp": (15, 25)},
        {"name": "جمع الحطب لأفران الخباز", "gold": (22, 38), "exp": (18, 32)},
        {"name": "توصيل رسالة سرية لعمدة القرية المجاورة", "gold": (30, 45), "exp": (25, 40)},
        {"name": "تنظيف أطراف القرية من غوبلن ضال", "gold": (25, 45), "exp": (30, 50)},
        {"name": "مهاجمة مخبأ صغير لغوبلن مبتدئين", "gold": (35, 45), "exp": (40, 65)},
    ],
    "C": [
        {"name": "التنقيب وحراسة أطراف غابة الظلام", "gold": (35, 60), "exp": (45, 80)},
        {"name": "قتل مجموعة من الذئاب المتوحشة في الوادي", "gold": (40, 70), "exp": (50, 95)},
        {"name": "طرد الهياكل العظمية من المقبرة القديمة", "gold": (45, 75), "exp": (60, 105)},
        {"name": "جمع جذور نبات الظل السام من أعماق الغابة", "gold": (50, 80), "exp": (70, 110)},
        {"name": "حراسة قافلة تجارية عبر ممر الجبال المظلم", "gold": (60, 85), "exp": (75, 120)},
    ],
    "B": [
        {"name": "تطهير كهف العناكب السامة العملاقة", "gold": (65, 110), "exp": (155, 185)},
        {"name": "مقاتلة وقهر ملك الغوبلن وجيشه الخاص", "gold": (100, 150), "exp": (180, 220)},
        {"name": "جمع سموم العقارب الكبيرة لصانعي الجرعات", "gold": (70, 120), "exp": (160, 195)},
        {"name": "إنقاذ مستكشف ضائع في المستنقعات السامة", "gold": (85, 135), "exp": (170, 210)},
    ],
    "A": [
        {"name": "مواجهة وحش الغابة العملاق", "gold": (125, 220), "exp": (195, 250)},
        {"name": "تدمير معسكر العمالقة المارقين في الجبال", "gold": (150, 270), "exp": (220, 280)},
        {"name": "اصطياد وحش الكايميرا المجنح الخطير", "gold": (180, 310), "exp": (250, 300)},
    ],
    "S": [
        {"name": "مقاتلة التنين الأحمر الأسطوري في كهفه الحارق", "gold": (500, 1000), "exp": (800, 1500)},
        {"name": "إخضاع حارس البوابة السحرية الأبدي", "gold": (600, 1200), "exp": (1000, 2000)},
    ]
}

def check_and_upgrade_rank(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT exp, rank FROM players WHERE user_id = ?", (user_id,))
    data = cursor.fetchone()
    
    if not data:
        conn.close()
        return ""
        
    exp, current_rank = data
    reward_msg = ""
    
    if exp >= 50000 and current_rank != 'S':
        cursor.execute("UPDATE players SET rank = 'S', armor = 'دروع الفولاذ النقي', defense_bonus = 60 WHERE user_id = ?", (user_id,))
        reward_msg = "\n\n🎉 مبروك! وصلت للمرتبة الأسطورية **S** وحصلت على (دروع الفولاذ النقي بنسبة 60% دفاع)!"
    elif exp >= 20000 and current_rank in ['D', 'C', 'B']:
        cursor.execute("UPDATE players SET rank = 'A', weapon = 'سيف الفولاذ النقي', damage = damage + 22 WHERE user_id = ?", (user_id,))
        reward_msg = "\n\n🏆 ترقيت للمرتبة **A**! وحصلت على (سيف الفولاذ النقي بدمج 75 + 30% زيادة)!"
    elif exp >= 5000 and current_rank in ['D', 'C']:
        cursor.execute("UPDATE players SET rank = 'B', armor = 'دروع حديدية متكاملة', defense_bonus = 30 WHERE user_id = ?", (user_id,))
        reward_msg = "\n\n⭐ ترقيت للمرتبة **B**! وحصلت على (دروع حديدية بنسبة 30% دفاع)!"
    elif exp >= 1000 and current_rank == 'D':
        cursor.execute("UPDATE players SET rank = 'C', weapon = 'سيف حديدي مطور', damage = damage + 3 WHERE user_id = ?", (user_id,))
        reward_msg = "\n\n✨ ترقيت للمرتبة **C**! وحصلت على (سيف حديدي مع 25% زيادة ضرر)!"

    conn.commit()
    conn.close()
    return reward_msg

# --- 4. قسم الردود وأوامر البوت ---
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
        username, job, hp, damage, gold, armor, defense_bonus, weapon, pet, potions, hunting_balls, hunting_blueprints, creature_detector, exp, rank = data
        await update.message.reply_text(
            f"📜 **بطاقة شخصيتك:**\n"
            f"👤 الاسم: {username}\n"
            f"🏅 الرتبة: {rank} (الخبرة: {exp} XP)\n"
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

async def inventory_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    data = get_player_profile(user.id)
    
    if data:
        username, job, hp, damage, gold, armor, defense_bonus, weapon, pet, potions, hunting_balls, hunting_blueprints, creature_detector, exp, rank = data
        await update.message.reply_text(
            f"🎒 **حقيبة ومخزن المغامر ({username}):**\n\n"
            f"🪙 المال: {gold} قطعة ذهبية\n"
            f"🛡️ الدروع المجهزة: {armor} (حماية: {defense_bonus}%)\n"
            f"🗡️ الأسلحة: {weapon} (ضرر: {damage})\n"
            f"🐾 الحيوانات الأليفة: {pet}\n"
            f"🧪 مشروبات العلاج السحرية: {potions}\n"
            f"🔴 كرات الصيد: {hunting_balls}\n"
            f"📜 مخططات البحث: {hunting_blueprints}\n"
            f"📡 كاشف المخلوقات السحرية: {creature_detector}"
        )
    else:
        await update.message.reply_text("أنت غير مسجل في النقابة بعد! اكتب **تسجيل** للبدء.")

async def store_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    data = get_player_profile(user.id)
    if not data:
        await update.message.reply_text("أنت غير مسجل في النقابة! اكتب **تسجيل** أولاً.")
        return
        
    keyboard = [["شراء منتج"], ["بيع منتج"]]
    reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
    await update.message.reply_text("🏪 أهلاً بك في متجر النقابة العام! ماذا تريد أن تفعل؟", reply_markup=reply_markup)

async def store_buy_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        ["مشروبات علاجية"],
        ["ادوات القتال"],
        ["ادوات الصيد"]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
    await update.message.reply_text("🛒 اختر القسم الذي تريد الشراء منه:", reply_markup=reply_markup)

async def store_buy_potions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT gold FROM players WHERE user_id = ?", (user.id,))
    row = cursor.fetchone()
    
    if not row:
        conn.close()
        return
        
    gold = row[0]
    cost = 20
    if gold >= cost:
        cursor.execute("UPDATE players SET gold = gold - ?, potions = potions + 1 WHERE user_id = ?", (cost, user.id))
        conn.commit()
        conn.close()
        await update.message.reply_text("🧪 تم شراء مشروب علاجي واحد بنجاح مقابل 20 قطعة ذهبية! (يسترجع 100 نقطة صحة).")
    else:
        conn.close()
        await update.message.reply_text(f"❌ لا تملك ما يكفي من الذهب! رصيدك: {gold} ذهبة، وتحتاج إلى {cost} ذهبة.")

async def store_buy_combat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT job, gold FROM players WHERE user_id = ?", (user.id,))
    row = cursor.fetchone()
    
    if not row:
        conn.close()
        return
        
    job, gold = row
    
    # التحقق من المهنة وشراء الأداة الخاصة بها
    if job == "مغامر":
        cost = 150
        if gold >= cost:
            cursor.execute("UPDATE players SET gold = gold - ?, damage = damage + 10, weapon = 'سيف متطور مقوى' WHERE user_id = ?", (cost, user.id))
            conn.commit()
            message = "⚔️ اشتريت (سيف متطور مقوى) للمغامر مقابل 150 ذهبة! زاد ضررك بـ 10."
        else:
            message = f"❌ الذهب غير كافٍ! تحتاج إلى {cost} ذهبة."
    elif job == "ساحر":
        cost = 180
        if gold >= cost:
            cursor.execute("UPDATE players SET gold = gold - ?, damage = damage + 15, weapon = 'عصى سحرية أسطورية متطورة' WHERE user_id = ?", (cost, user.id))
            conn.commit()
            message = "⚡ اشتريت (عصى سحرية أسطورية متطورة) مقابل 180 ذهبة! زاد ضررك بـ 15."
        else:
            message = f"❌ الذهب غير كافٍ! تحتاج إلى {cost} ذهبة."
    elif job == "قناص":
        cost = 160
        if gold >= cost:
            cursor.execute("UPDATE players SET gold = gold - ?, damage = damage + 12, weapon = 'قوس القنص السريع' WHERE user_id = ?", (cost, user.id))
            conn.commit()
            message = "🏹 اشتريت (قوس القنص السريع) مقابل 160 ذهبة! زاد ضررك بـ 12."
        else:
            message = f"❌ الذهب غير كافٍ! تحتاج إلى {cost} ذهبة."
    else:
        message = "❌ مهنتك غير معروفة للمتجر!"
        
    conn.close()
    await update.message.reply_text(message)

async def store_buy_hunting(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT gold FROM players WHERE user_id = ?", (user.id,))
    row = cursor.fetchone()
    
    if not row:
        conn.close()
        return
        
    gold = row[0]
    cost = 50 # تكلفة حزمة كرات الصيد ومخططات البحث
    if gold >= cost:
        cursor.execute("UPDATE players SET gold = gold - ?, hunting_balls = hunting_balls + 3, hunting_blueprints = hunting_blueprints + 1 WHERE user_id = ?", (cost, user.id))
        conn.commit()
        conn.close()
        await update.message.reply_text("🔴📜 تم شراء (3 كرات صيد + 1 مخطط بحث) بنجاح مقابل 50 قطعة ذهبية!")
    else:
        conn.close()
        await update.message.reply_text(f"❌ الذهب غير كافٍ! رصيدك: {gold} ذهبة، وتحتاج إلى {cost} ذهبة.")

async def store_sell_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT potions, hunting_balls FROM players WHERE user_id = ?", (user.id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return
        
    potions, hunting_balls = row
    await update.message.reply_text(
        f"💰 **نافذة بيع المنتجات:**\n"
        f"لديك في المخزن:\n"
        f"- مشروبات علاجية: {potions} (سعر البيع 10 ذهبات للمشروب)\n"
        f"- كرات صيد: {hunting_balls} (سعر البيع 15 ذهبة للكرة)\n\n"
        f"اكتب **بيع مشروب** أو **بيع كرة** لإتمام البيع."
    )

async def quest_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT rank, last_quest_time FROM players WHERE user_id = ?", (user.id,))
    player_data = cursor.fetchone()
    
    if not player_data:
        conn.close()
        await update.message.reply_text("أنت غير مسجل في النقابة! اكتب **تسجيل** أولاً.")
        return
        
    rank, last_quest_time = player_data
    current_time = time.time()
    
    cooldown = 600
    if current_time - last_quest_time < cooldown:
        remaining = int((cooldown - (current_time - last_quest_time)) / 60)
        await update.message.reply_text(f"⏳ أنت متعب ومجهد! يرجى الانتظار لمدة {remaining} دقائق أخرى قبل القيام بمهمة جديدة.")
        conn.close()
        return

    available_quests = QUESTS_DATABASE.get(rank, QUESTS_DATABASE["D"])
    quest = random.choice(available_quests)
    
    earned_gold = random.randint(quest["gold"][0], quest["gold"][1])
    earned_exp = random.randint(quest["exp"][0], quest["exp"][1])
    
    cursor.execute('''
        UPDATE players 
        SET gold = gold + ?, exp = exp + ?, last_quest_time = ? 
        WHERE user_id = ?
    ''', (earned_gold, earned_exp, current_time, user.id))
    
    conn.commit()
    conn.close()
    
    upgrade_message = check_and_upgrade_rank(user.id)
    
    await update.message.reply_text(
        f"📜 **تم إتمام المهمة بنجاح!**\n"
        f"⚔️ المهمة: {quest['name']}\n"
        f"🪙 المكاسب: +{earned_gold} قطعة ذهبية\n"
        f"📈 الخبرة المكتسبة: +{earned_exp} XP"
        f"{upgrade_message}"
    )

if __name__ == '__main__':
    init_db()
    keep_alive()
    
    TOKEN = "8796360227:AAE5C31zWHti_V_0TJ5lX3vZVKFBuIlMIps"
    
    application = ApplicationBuilder().token(TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("profile", profile_command))
    application.add_handler(MessageHandler(filters.Text(["تسجيل"]), register_menu))
    application.add_handler(MessageHandler(filters.Text(["مهام"]), quest_message_handler))
    application.add_handler(MessageHandler(filters.Text(["حقيبة", "انفنتوري", "مخزن"]), inventory_command))
    application.add_handler(MessageHandler(filters.Text(["متجر"]), store_menu))
    application.add_handler(MessageHandler(filters.Text(["شراء منتج"]), store_buy_menu))
    application.add_handler(MessageHandler(filters.Text(["بيع منتج"]), store_sell_menu))
    application.add_handler(MessageHandler(filters.Text(["مشروبات علاجية"]), store_buy_potions))
    application.add_handler(MessageHandler(filters.Text(["ادوات القتال"]), store_buy_combat))
    application.add_handler(MessageHandler(filters.Text(["ادوات الصيد"]), store_buy_hunting))
    application.add_handler(MessageHandler(filters.Text(JOBS), handle_job_choice))

    print("البوت يعمل مع نظام المتجر المخصص للمهن وأدوات الصيد والقتال...")
    application.run_polling()

