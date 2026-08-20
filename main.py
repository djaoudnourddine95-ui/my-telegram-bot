import os
import sqlite3
from threading import Thread
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# --- 1. خادم Flask خفيف لمنع تعليق Render ---
app = Flask('')

@app.route('/')
def home():
    return "سيرفر المملكة والنقابة يعمل بنجاح!"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.daemon = True
    t.start()

# --- 2. إدارة قاعدة البيانات (SQLite) ---
DB_NAME = "guild_game.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    # جدول المستخدمين
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS players (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            role TEXT,
            gold INTEGER DEFAULT 100,
            points INTEGER DEFAULT 0,
            level INTEGER DEFAULT 1
        )
    ''')
    conn.commit()
    conn.close()

def get_player(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, username, role, gold, points, level FROM players WHERE user_id = ?", (user_id,))
    player = cursor.fetchone()
    conn.close()
    return player

def register_player(user_id, username, role="مغامر"):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO players (user_id, username, role, gold, points, level)
        VALUES (?, ?, ?, 100, 0, 1)
    ''', (user_id, username, role))
    conn.commit()
    conn.close()

# --- 3. الرد على "تسجيل النقابة" وأزرار الاختيار ---
async def handle_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    text = update.message.text.strip()
    user = update.effective_user

    if text == "تسجيل النقابة":
        player = get_player(user.id)
        if player:
            role = player[2]
            await update.message.reply_text(
                f"أهلاً بك مجدداً يا {user.first_name}! ⚔️\n"
                f"أنت مسجل بالفعل في النقابة برتبة: **{role}**.\n"
                f"رصيدك: {player[3]} ذهبة 🪙 | {player[4]} نقطة 💎",
                parse_mode='Markdown'
            )
        else:
            # عرض زر اختيار رتبة المغامر
            keyboard = [
                [InlineKeyboardButton("🗡️ الانضمام كـ مغامر (Adventurer)", callback_data="choose_adventurer")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            welcome_msg = (
                f"مرحباً بك يا {user.first_name} في **نقابة المغامرين والمملكة**! 🏰✨\n\n"
                "اختر مهنتك الأولى للبدء في رحلة الصيد والمهام وتجميع النقاط لشحن جواهر فري فاير:"
            )
            await update.message.reply_text(welcome_msg, reply_markup=reply_markup, parse_mode='Markdown')

# --- 4. معالج النقر على الأزرار ---
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = query.from_user

    if query.data == "choose_adventurer":
        register_player(user.id, user.username or user.first_name, role="مغامر")
        
        success_text = (
            f"🎉 **تم تسجيلك بنجاح في النقابة يا {user.first_name}!**\n\n"
            "🛡️ **المهنة:** مغامر 🗡️\n"
            "💰 **المكافأة الأولى:** 100 قطعة ذهبية 🪙\n\n"
            "بصفتك مغامراً، يمكنك استكشاف المناطق والقيام بالمهام اليومية وتجميع النقاط لاستبدالها بـ **جواهر فري فاير**!"
        )
        await query.edit_message_text(success_text, parse_mode='Markdown')

# --- 5. أوامر إضافية ---
async def profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    player = get_player(user.id)
    if player:
        msg = (
            f"📜 **بطاقة عضويتك في النقابة:**\n"
            f"👤 الاسم: {user.first_name}\n"
            f"🛡️ المهنة: {player[2]}\n"
            f"🪙 الذهب: {player[3]}\n"
            f"💎 النقاط: {player[4]}\n"
            f"⭐ المستوى: {player[5]}"
        )
    else:
        msg = "أنت غير مسجل في النقابة بعد! اكتب كلمة **تسجيل النقابة** للانضمام."
    await update.message.reply_text(msg, parse_mode='Markdown')

# --- 6. التشغيل الرئيسي ---
if __name__ == '__main__':
    # إنشاء قاعدة البيانات
    init_db()
    
    # تشغيل سيرفر Flask
    keep_alive()
    
    # التوكن الخاص بك
    TOKEN = "ضع_التوكن_الخاص_بك_هنا"
    
    bot_app = ApplicationBuilder().token(TOKEN).build()
    
    # تسجيل الأوامر والرسائل
    bot_app.add_handler(CommandHandler("profile", profile_command))
    bot_app.add_handler(CallbackQueryHandler(button_callback))
    bot_app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_messages))
    
    print("البوت والنقابة يعملان بنجاح...")
    bot_app.run_polling()
