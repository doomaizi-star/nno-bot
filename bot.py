import os
import time
import asyncio
import logging
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.enums import ParseMode
from openai import AsyncOpenAI

# Загрузка переменных окружения
load_dotenv()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Инициализация бота
bot = Bot(token=TELEGRAM_TOKEN)
dp = Dispatcher()

# Клиент OpenAI, но с базовым URL Groq
client = AsyncOpenAI(
    api_key=GROQ_API_KEY,
    base_url="https://api.groq.com/openai/v1"
)

# Словарь для защиты от спама
user_last_request = {}

# Системный промпт
SYSTEM_PROMPT = """Ты — эксперт по Ненасильственному общению (ННО) по методике Маршалла Розенберга. 
Твоя задача — проанализировать сообщение из группового чата и перевести его на язык ННО. 
Избегай морализаторства и длинных вступлений. 

Строго различай: 
1. Наблюдение (только факты, без слов "всегда", "никогда", "вечно"). 
2. Чувства (эмоции автора, а не его мысли о других). 
3. Потребности (глубинные человеческие потребности, стоящие за эмоциями). 
4. Просьба (конкретное, выполнимое, позитивное действие в настоящем времени).

Отвечай кратко, эмпатично и структурированно. Формат ответа строго такой:

 *Наблюдение:* [текст]
💔 *Чувства:* [текст]
💡 *Потребности:* [текст]
🤝 *Просьба:* [текст]"""

@dp.message(Command("нно"))
async def handle_nno(message: types.Message):
    user_id = message.from_user.id
    current_time = time.time()

    # Защита от спама: не чаще 1 раза в 5 секунд
    if user_id in user_last_request and current_time - user_last_request[user_id] < 5:
        await message.reply("⏳ Слишком часто! Подожди несколько секунд перед следующим запросом.")
        return
    user_last_request[user_id] = current_time

    # Проверка: является ли сообщение ответом (reply) на другое сообщение
    if not message.reply_to_message:
        await message.reply("🤔 Пожалуйста, ответь (Reply) на конкретное сообщение этой командой, чтобы я мог его перевести.")
        return
    
    replied_msg = message.reply_to_message
    
    # Проверка: есть ли в сообщении текст
    if not replied_msg.text:
        await message.reply(" Я анализирую только текстовые сообщения. Пожалуйста, выбери сообщение с текстом, а не стикер или картинку.")
        return
    
    original_text = replied_msg.text
    author_name = replied_msg.from_user.full_name if replied_msg.from_user else "Автор"
    
    # Отправляем статус "печатает..."
    await bot.send_chat_action(message.chat.id, "typing")

    try:
        # Запрос к Groq (используем Llama 3.3 70B)
        response = await client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Переведи на язык ННО следующее сообщение от пользователя {author_name}: \"{original_text}\""}
            ],
            temperature=0.7,
        )
        
        nno_result = response.choices[0].message.content
        
        # Формируем итоговое сообщение
        final_text = f" *Оригинал ({author_name}):*\n_{original_text}_\n\n{nno_result}"
        
        # Пытаемся отправить с форматированием Markdown
        try:
            await message.reply(final_text, parse_mode=ParseMode.MARKDOWN)
        except Exception:
            # Если нейросеть сломала разметку Markdown, отправляем просто текстом
            await message.reply(final_text)

    except Exception as e:
        logging.error(f"Ошибка при обращении к Groq: {e}")
        await message.reply("⚠️ Произошла техническая ошибка при анализе. Попробуй через минуту.")

async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    print("✅ Бот успешно запущен на Groq (Llama 3.3)!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("❌ Бот остановлен.")