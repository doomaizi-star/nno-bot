import os
import time
import asyncio
import logging
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.enums import ParseMode
from aiogram.types import Update
from openai import AsyncOpenAI
from aiohttp import web

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Загрузка переменных окружения
load_dotenv()

# Получаем токены
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# URL твоего Space (ЗАМЕНИ НА СВОЙ, если отличается!)
# Формат: https://{имя-пользователя}-{имя-space}.hf.space
WEBHOOK_URL = "https://slidermoon-nno-bot.hf.space"

print("=" * 50)
print("ПРОВЕРКА СЕКРЕТОВ:")
if TELEGRAM_TOKEN:
    print(f"✅ TELEGRAM_TOKEN найден: {TELEGRAM_TOKEN[:10]}...{TELEGRAM_TOKEN[-5:]}")
else:
    print("❌ TELEGRAM_TOKEN НЕ НАЙДЕН!")
    exit(1)
    
if GROQ_API_KEY:
    print(f"✅ GROQ_API_KEY найден: {GROQ_API_KEY[:10]}...{GROQ_API_KEY[-5:]}")
else:
    print("❌ GROQ_API_KEY НЕ НАЙДЕН!")
    exit(1)
print("=" * 50)

# Инициализация бота
bot = Bot(token=TELEGRAM_TOKEN)
dp = Dispatcher()

# Клиент Groq
client = AsyncOpenAI(
    api_key=GROQ_API_KEY,
    base_url="https://api.groq.com/openai/v1"
)

user_last_request = {}

SYSTEM_PROMPT = """Ты — эксперт по Ненасильственному общению (ННО) по методике Маршалла Розенберга. 
Твоя задача — проанализировать сообщение из группового чата и перевести его на язык ННО. 

Строго различай: 
1. Наблюдение (только факты)
2. Чувства (эмоции автора)
3. Потребности (глубинные потребности)
4. Просьба (конкретное действие)

Отвечай кратко и структурированно с эмодзи.

Формат:
🔍 *Наблюдение:* [текст]
💔 *Чувства:* [текст]
💡 *Потребности:* [текст]
 *Просьба:* [текст]"""

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.reply("🦒 Бот ННО работает! Ответь на любое сообщение командой /нно")

@dp.message(Command("нно"))
async def handle_nno(message: types.Message):
    user_id = message.from_user.id
    current_time = time.time()

    if user_id in user_last_request and current_time - user_last_request[user_id] < 5:
        await message.reply("⏳ Слишком часто! Подожди несколько секунд.")
        return
    user_last_request[user_id] = current_time

    if not message.reply_to_message:
        await message.reply("🤔 Ответь (Reply) на сообщение этой командой.")
        return
    
    replied_msg = message.reply_to_message
    
    if not replied_msg.text:
        await message.reply(" Я анализирую только текст.")
        return
    
    original_text = replied_msg.text
    author_name = replied_msg.from_user.full_name if replied_msg.from_user else "Автор"
    
    await bot.send_chat_action(message.chat.id, "typing")

    try:
        response = await client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Переведи на язык ННО: \"{original_text}\""}
            ],
            temperature=0.7,
        )
        
        nno_result = response.choices[0].message.content
        
        final_text = f" *Оригинал ({author_name}):*\n_{original_text}_\n\n{nno_result}"
        
        try:
            await message.reply(final_text, parse_mode=ParseMode.MARKDOWN)
        except:
            await message.reply(final_text)

    except Exception as e:
        logging.error(f"Ошибка Groq: {e}")
        await message.reply("⚠️ Ошибка при анализе. Попробуй позже.")

# Обработчик webhook от Telegram
async def webhook_handler(request: web.Request):
    try:
        data = await request.json()
        update = Update.model_validate(data, context={"bot": bot})
        await dp.feed_update(bot, update)
        return web.Response(text="ok")
    except Exception as e:
        logging.error(f"Ошибка webhook: {e}")
        return web.Response(text="error", status=500)

# Главная страница
async def index_handler(request: web.Request):
    return web.Response(text="🦒 NNO Bot is running!")

# Функции запуска и остановки (ОБЯЗАТЕЛЬНО с параметром app!)
async def on_startup(app):
    logging.info("🚀 Устанавливаем webhook...")
    try:
        await bot.set_webhook(
            url=WEBHOOK_URL,
            allowed_updates=dp.resolve_used_update_types(),
            drop_pending_updates=True
        )
        logging.info(f"✅ Webhook установлен на {WEBHOOK_URL}")
    except Exception as e:
        logging.error(f"❌ Ошибка установки webhook: {e}")

async def on_shutdown(app):
    logging.info(" Удаляем webhook...")
    try:
        await bot.delete_webhook()
        logging.info("✅ Webhook удален")
    except Exception as e:
        logging.error(f"Ошибка удаления webhook: {e}")

def create_app():
    app = web.Application()
    
    # Регистрируем обработчики
    app.router.add_get("/", index_handler)
    app.router.add_post("/", webhook_handler)
    
    # Запуск и остановка
    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)
    
    return app

if __name__ == "__main__":
    logging.info("=" * 50)
    logging.info("🦒 ЗАПУСК NNO BOT (WEBHOOK)")
    logging.info("=" * 50)
    
    app = create_app()
    web.run_app(app, host="0.0.0.0", port=7860)