import asyncio
import logging
import sqlite3
import aiohttp
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

# --- CONFIG ---
TOKEN = "8672637013:AAG9xQB57rgo90VFnyyzL6c_VHAd68PjCW0"
CHECK_INTERVAL = 60 

logging.basicConfig(level=logging.INFO)

# --- DATABASE ---
def init_db():
    with sqlite3.connect('users_monitor.db') as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS targets 
                        (username TEXT, user_id INTEGER, PRIMARY KEY (username, user_id))''')

def add_target(u, uid):
    try:
        with sqlite3.connect('users_monitor.db') as conn:
            conn.execute("INSERT INTO targets VALUES (?, ?)", (u.lower().strip().replace('@', ''), uid))
        return True
    except: return False

def get_user_targets(uid):
    with sqlite3.connect('users_monitor.db') as conn:
        return conn.execute("SELECT username FROM targets WHERE user_id = ?", (uid,)).fetchall()

def get_all_targets():
    with sqlite3.connect('users_monitor.db') as conn:
        return conn.execute("SELECT username, user_id FROM targets").fetchall()

def remove_target(u, uid):
    with sqlite3.connect('users_monitor.db') as conn:
        conn.execute("DELETE FROM targets WHERE username = ? AND user_id = ?", (u.lower(), uid))

# --- LOGIC ---
async def check_username(u):
    url = f"https://t.me/{u}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as resp:
                t = await resp.text()
                if "tgme_page_extra" not in t and "View in Telegram" not in t:
                    return True
                return False
    except: return False

# --- UI & HANDLERS ---
bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

def main_menu():
    kb = InlineKeyboardBuilder()
    kb.row(types.InlineKeyboardButton(text="✨ Добавить юзернейм", callback_data="add"))
    kb.row(types.InlineKeyboardButton(text="📊 Мои подписки", callback_data="list"))
    kb.row(types.InlineKeyboardButton(text="🛡 Инфо", callback_data="help"))
    return kb.as_markup()

@dp.message(Command("start"))
async def cmd_start(m: types.Message):
    await m.answer(
        f"🌟 <b>Приветствуем, {m.from_user.first_name}!</b>\n\n"
        "Это профессиональный сервис мониторинга юзернеймов.\n"
        "Мы следим за целями 24/7 и уведомляем мгновенно.\n\n"
        "<i>Используйте кнопки ниже для управления:</i>",
        reply_markup=main_menu()
    )

@dp.callback_query(F.data == "help")
async def help_cb(c: types.CallbackQuery):
    await c.message.answer(
        "💎 <b>Как это работает?</b>\n\n"
        "1️⃣ Вы вводите желаемый юзернейм.\n"
        "2️⃣ Бот проверяет его доступность каждую минуту.\n"
        "3️⃣ Как только имя освобождается — вы получаете пуш-уведомление.\n\n"
        "Команды:\n"
        "• <code>/track имя</code>\n"
        "• <code>/stop имя</code>"
    )
    await c.answer()

@dp.callback_query(F.data == "list")
async def list_cb(c: types.CallbackQuery):
    targets = get_user_targets(c.from_user.id)
    if not targets:
        await c.message.answer("📡 <b>Список мониторинга пуст.</b>")
    else:
        res = "🔍 <b>Ваши активные цели:</b>\n\n"
        for t in targets:
            res += f"▫️ <code>@{t[0]}</code>\n"
        await c.message.answer(res)
    await c.answer()

@dp.callback_query(F.data == "add")
async def add_btn(c: types.CallbackQuery):
    await c.message.answer("📝 <b>Отправьте юзернейм (без @):</b>")
    await c.answer()

@dp.message(F.text & ~F.text.startswith("/"))
async def quick_add(m: types.Message):
    name = m.text.replace("@", "").strip().lower()
    if len(name) < 4:
        return await m.answer("❌ <b>Ошибка:</b> Слишком короткое имя.")
    
    if add_target(name, m.from_user.id):
        await m.answer(f"🚀 <b>Цель @{name} принята!</b>\nЯ сообщу, когда она станет свободна.")
    else:
        await m.answer("🔔 Вы уже отслеживаете это имя.")

@dp.message(Command("stop"))
async def stop_cmd(m: types.Message):
    name = m.text.replace("/stop", "").replace("@", "").strip().lower()
    remove_target(name, m.from_user.id)
    await m.answer(f"🗑 <b>@{name}</b> удален из списка.")

# --- MONITORING LOOP ---
async def monitor_loop():
    while True:
        targets = get_all_targets()
        for username, user_id in targets:
            if await check_username(username):
                try:
                    await bot.send_message(
                        user_id,
                        f"📢 <b>𝗨𝗦𝗘𝗥𝗡𝗔𝗠𝗘 𝗗𝗥𝗢𝗣𝗣𝗘𝗗!</b>\n"
                        f"━━━━━━━━━━━━━━━\n"
                        f"⚡️ Имя <code>@{username}</code> теперь свободно!\n"
                        f"━━━━━━━━━━━━━━━\n"
                        f"👉 <a href='https://t.me/{username}'>Нажать и забрать</a>",
                        disable_web_page_preview=True
                    )
                    remove_target(username, user_id)
                except: pass
            await asyncio.sleep(2)
        await asyncio.sleep(CHECK_INTERVAL)

async def main():
    init_db()
    asyncio.create_task(monitor_loop())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())