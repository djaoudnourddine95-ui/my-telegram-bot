import random
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

user_balances = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('أهلاً بك في عالم المغامرة! استخدم /work لجمع الراتب، /balance لمعرفة رصيدك، و /gamble للمقامرة بـ 50%.')

async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    points = user_balances.get(user_id, 0)
    await update.message.reply_text(f'رصيدك الحالي هو: {points} نقطة 💰')

async def work(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    salary = random.randint(10, 100)
    user_balances[user_id] = user_balances.get(user_id, 0) + salary
    await update.message.reply_text(f'لقد عملت بجد وحصلت على {salary} نقطة! رصيدك الآن: {user_balances[user_id]} 💵')

async def gamble(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    current_points = user_balances.get(user_id, 0)
    
    if current_points < 10:
        await update.message.reply_text('ليس لديك نقاط كافية للمقامرة! اعمل أولاً باستخدام /work.')
        return

    if random.choice([True, False]):
        win = 50
        user_balances[user_id] += win
        await update.message.reply_text(f'مبروك! ربحت 50 نقطة! رصيدك الآن: {user_balances[user_id]} 🎉')
    else:
        loss = 50
        user_balances[user_id] -= loss
        await update.message.reply_text(f'للأسف خسرت 50 نقطة! رصيدك الآن: {user_balances[user_id]} 💔')

if __name__ == '__main__':
    app = ApplicationBuilder().token("8796360227:AAE5C31zWHti_V_0TJ5lX3vZVKFBuIlMIps").build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("balance", balance))
    app.add_handler(CommandHandler("work", work))
    app.add_handler(CommandHandler("gamble", gamble))
    
    app.run_polling()
