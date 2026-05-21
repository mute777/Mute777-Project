import logging
import json
import os
from datetime import date
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    filters,
    CallbackContext,
    ConversationHandler,
)

# --- НАСТРОЙКИ ---
TOKEN = '8689663364:AAEpDc5WoMO6tV4h1B5wlhKqX0sus5HHdTo'  # <-- ВСТАВЬ СЮДА СВОЙ ТОКЕН
DATA_FILE = "data.json"
# ------------------

# Состояния для диалога (шаги)
GOAL_NAME, GOAL_AMOUNT, GOAL_DAYS = range(3)

# --- Функции для работы с данными (файл) ---
def load_data():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return {}
    return {}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

USER_DATA = load_data()

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


# --- КОМАНДА /START ---
async def start(update: Update, context: CallbackContext):
    user_id = str(update.message.from_user.id)

    # Клавиатура с кнопками, доступная ВСЕГДА
    keyboard = [
        [KeyboardButton('💰 Поставить цель'), KeyboardButton('🔄 Изменить цель')],
        [KeyboardButton('📊 Показать прогресс')]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

    await update.message.reply_text(
        "Привет! Я помогу тебе накопить на мечту.\nИспользуй кнопки для управления.",
        reply_markup=reply_markup,
    )
    
    return ConversationHandler.END


# --- НАЧАТЬ УСТАНОВКУ/ИЗМЕНЕНИЕ ЦЕЛИ ---
async def begin_setup(update: Update, context: CallbackContext):
    user_id = str(update.message.from_user.id)
    
    # Сохраняем текущие накопления, если они есть
    current_savings = USER_DATA.get(user_id, {}).get("saved", 0)
    
    # Очищаем параметры цели, но оставляем накопленную сумму
    USER_DATA[user_id] = {"saved": current_savings}
    
    await update.message.reply_text("Напиши свою финансовую цель (например: 'Новый телефон'):")
    return GOAL_NAME


# --- ВВОД НАЗВАНИЯ ЦЕЛИ ---
async def set_goal_name(update: Update, context: CallbackContext):
    user_id = str(update.message.from_user.id)
    USER_DATA[user_id]['goal'] = update.message.text

    await update.message.reply_text(f"Цель: {update.message.text}.\nТеперь напиши сумму, которую хочешь накопить:")
    return GOAL_AMOUNT


# --- ВВОД СУММЫ ---
async def set_goal_amount(update: Update, context: CallbackContext):
    user_id = str(update.message.from_user.id)

    try:
        amount = int(update.message.text)
        USER_DATA[user_id]['amount'] = amount

        await update.message.reply_text(f"Сумма цели: {amount} ₽.\nЗа сколько дней планируешь её накопить?")
        return GOAL_DAYS
        
    except ValueError:
        await update.message.reply_text("Сумма должна быть целым числом! Попробуй ещё раз.")
        return GOAL_AMOUNT 


# --- ВВОД СРОКА (ДНЕЙ) ---
async def set_goal_days(update: Update, context: CallbackContext):
    user_id = str(update.message.from_user.id)

    try:
        days = int(update.message.text)
        USER_DATA[user_id]['days'] = days
        
        # Сохраняем дату старта
        USER_DATA[user_id]['start_date'] = str(date.today())
            
        save_data(USER_DATA)
        
        await update.message.reply_text(
            f"✅ Цель установлена!\nНазвание: {USER_DATA[user_id]['goal']}\nСумма: {USER_DATA[user_id]['amount']} ₽\nСрок: {USER_DATA[user_id]['days']} дней"
        )
        
    except ValueError:
        await update.message.reply_text("Срок должен быть целым числом! Введи количество дней.")
        return GOAL_DAYS

    return ConversationHandler.END


# --- ЕЖЕДНЕВНЫЙ ВЗНОС ---
async def daily_save(update: Update, context: CallbackContext):
    user_id = str(update.message.from_user.id)

    if user_id not in USER_DATA or 'amount' not in USER_DATA[user_id]:
        await update.message.reply_text("Сначала поставь цель через команду /start")
        return

    try:
        save_today = int(update.message.text)

        if save_today < 0:
            await update.message.reply_text("Сумма не может быть отрицательной!")
            return

        USER_DATA[user_id]['saved'] += save_today
        save_data(USER_DATA)

        total = USER_DATA[user_id]['amount']
        saved = USER_DATA[user_id]['saved']
        
        percent = min(round((saved / total) * 100), 100)
        
        filled = '●' * (percent // 10)
        empty = '○' * (10 - len(filled))
        
        await update.message.reply_text(
            f"💰 Отложено сегодня: {save_today} ₽\n"
            f"📊 Прогресс: |{filled}{empty}| {percent}%\n"
            f"🎯 Цель: {USER_DATA[user_id]['goal']}\n"
            f"⏳ Срок: {USER_DATA[user_id]['days']} дней\n"
            f"💸 Всего нужно: {total} ₽\n"
            f"🏆 Накоплено всего: {saved} ₽"
        )

    except ValueError:
         # Проверяем, не команда ли это "Показать прогресс"
        if update.message.text == '📊 Показать прогресс':
             await show_summary(update, context)
             return
             
        await update.message.reply_text("Пожалуйста, введи число — сколько денег ты отложил сегодня.")


# --- ПОКАЗАТЬ ПРОГРЕСС ---
async def show_summary(update: Update, context: CallbackContext):
    user_id = str(update.message.from_user.id)
    
    if user_id not in USER_DATA or 'amount' not in USER_DATA[user_id]:
        await update.message.reply_text("Сначала поставь цель через команду /start")
        return

    data = USER_DATA[user_id]
    
    await update.message.reply_text(
        f"🎯 Текущая цель: {data['goal']}\n"
        f"💸 Сумма: {data['amount']} ₽\n"
        f"⏳ Срок: {data['days']} дней\n"
        f"🏆 Накоплено: {data.get('saved', 0)} ₽"
    )


def main():
    app = ApplicationBuilder().token(TOKEN).build()

    setup_handler = ConversationHandler(
        entry_points=[
             MessageHandler(filters.Regex('^💰 Поставить цель$|^🔄 Изменить цель$'), begin_setup)
         ],
         states={
             GOAL_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_goal_name)],
             GOAL_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_goal_amount)],
             GOAL_DAYS: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_goal_days)],
         },
         fallbacks=[],
     )
     
    app.add_handler(CommandHandler('start', start))
    app.add_handler(setup_handler) 
    app.add_handler(MessageHandler(filters.Regex('^📊 Показать прогресс$'), show_summary))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, daily_save)) 

    print("Бот запущен...")
    app.run_polling()


if __name__ == '__main__':
     main()