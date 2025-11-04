import asyncio
import json
import string
import random
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder

from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# === НАСТРОЙКИ ===
TOKEN = "8082770848:AAGhXN1LXoTT0W2P635S7lK0SxYTiJCGybA"  # 🔹 ВСТАВЬ СЮДА ТОКЕН
ADMIN_USERNAME = "KirillWee"

# === ФАЙЛЫ ДАННЫХ ===
SCRIPTS_FILE = "scripts.json"
CHANNELS_FILE = "channels.json"
STATS_FILE = "stats.json"
SUBS_FILE = "subs.json"

# === ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ===
def load_json(file):
    try:
        with open(file, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

def save_json(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def gen_key():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=12))

# === ИНИЦИАЛИЗАЦИЯ ===
bot = Bot(token=TOKEN)
dp = Dispatcher()

scripts = load_json(SCRIPTS_FILE)
channels = load_json(CHANNELS_FILE).get("channels", [])
stats = load_json(STATS_FILE)
subs_stats = load_json(SUBS_FILE)
if not subs_stats:
    subs_stats = {ch: 0 for ch in channels}
    save_json(SUBS_FILE, subs_stats)

# === FSM ДЛЯ /addscript ===
class ScriptStates(StatesGroup):
    waiting_for_text = State()
    waiting_for_name = State()

# === ПРОВЕРКА ПОДПИСОК ===
async def check_subs(user_id):
    for ch in channels:
        try:
            member = await bot.get_chat_member(ch, user_id)
            if member.status in ["left", "kicked"]:
                return False
        except:
            return False
    return True

# === АДМИН: ДОБАВИТЬ КАНАЛ ===
@dp.message(Command("addchannel"))
async def add_channel(message: types.Message):
    if message.from_user.username != ADMIN_USERNAME:
        return await message.answer("❌ У вас нет доступа.")
    await message.answer("🔗 Отправь @username канала для добавления:")

    @dp.message(F.chat.id == message.chat.id)
    async def get_channel(msg: types.Message):
        ch = msg.text.strip()
        if not ch.startswith("@"):
            return await msg.answer("⚠️ Канал должен начинаться с @")
        if ch in channels:
            await msg.answer("⚠️ Этот канал уже добавлен.")
            dp.message.unregister(get_channel)
            return
        channels.append(ch)
        save_json(CHANNELS_FILE, {"channels": channels})
        subs_stats[ch] = subs_stats.get(ch, 0)
        save_json(SUBS_FILE, subs_stats)
        await msg.answer(f"✅ Канал {ch} добавлен!")
        dp.message.unregister(get_channel)
    return

# === АДМИН: УДАЛИТЬ КАНАЛ (без FSM) ===
@dp.message(Command("delchannel"))
async def del_channel(message: types.Message):
    if message.from_user.username != ADMIN_USERNAME:
        return await message.answer("❌ У вас нет доступа.")
    
    args = message.text.split()
    if len(args) != 2:
        return await message.answer("⚠️ Использование: /delchannel @username_канала")
    
    ch = args[1].strip()
    if not ch.startswith("@"):
        ch = "@" + ch  # позволим ввод без @
    
    if ch not in channels:
        return await message.answer("❌ Канал не найден в списке обязательных подписок.")
    
    # Удаляем канал из списка channels
    try:
        channels.remove(ch)
    except ValueError:
        pass
    save_json(CHANNELS_FILE, {"channels": channels})
    
    # Удаляем статистику по этому каналу полностью (вариант A)
    if ch in subs_stats:
        del subs_stats[ch]
        save_json(SUBS_FILE, subs_stats)
    
    await message.answer(f"✅ Канал {ch} удалён из обязательных подписок и его статистика удалена.")
    
    # Уведомляем всех админов (сейчас только ADMIN_USERNAME)
    notify_text = f"🔔 Канал {ch} был удалён из списка обязательных подписок администратором @{message.from_user.username}."
    try:
        # отправляем уведомление по юзернейму админа
        await bot.send_message(f"@{ADMIN_USERNAME}", notify_text)
    except Exception:
        # если отправка по username не сработала, отправляем в тот же чат
        try:
            await message.answer(notify_text)
        except:
            pass

# === АДМИН: ДОБАВИТЬ СКРИПТ С FSM ===
@dp.message(Command("addscript"))
async def cmd_addscript(message: types.Message, state: FSMContext):
    if message.from_user.username != ADMIN_USERNAME:
        return await message.answer("❌ У вас нет доступа.")
    await state.clear()
    await message.answer("💾 Отправь текст скрипта:")
    await state.set_state(ScriptStates.waiting_for_text)

@dp.message(ScriptStates.waiting_for_text)
async def script_text_received(message: types.Message, state: FSMContext):
    await state.update_data(text=message.text.strip())
    await message.answer("📝 Теперь отправь название для скрипта:")
    await state.set_state(ScriptStates.waiting_for_name)

@dp.message(ScriptStates.waiting_for_name)
async def script_name_received(message: types.Message, state: FSMContext):
    data = await state.get_data()
    text = data.get("text")
    name = message.text.strip()
    key = gen_key()
    scripts[key] = {"name": name, "text": text}
    stats[key] = {"count": 0}
    save_json(SCRIPTS_FILE, scripts)
    save_json(STATS_FILE, stats)
    bot_name = (await bot.get_me()).username
    await message.answer(
        f"✅ Скрипт добавлен!\n\n"
        f"🔹 Название: {name}\n"
        f"🔹 Ключ скрипта (для удаления): {key}\n"
        f"🔗 Ссылка для получения:\n"
        f"https://t.me/{bot_name}?start={key}"
    )
    await state.clear()

# === АДМИН: ПОСМОТРЕТЬ СКРИПТЫ ===
@dp.message(Command("seescripts"))
async def see_scripts(message: types.Message):
    if message.from_user.username != ADMIN_USERNAME:
        return await message.answer("❌ Нет доступа.")
    if not scripts:
        return await message.answer("📭 Скриптов нет.")
    text = "📜 Список скриптов:\n\n"
    for k, s in scripts.items():
        text += f"Ключ: {k}\nНазвание: {s['name']}\nТекст: {s['text']}\n\n"
    await message.answer(text)

# === АДМИН: СТАТИСТИКА СКРИПТОВ ===
@dp.message(Command("static"))
async def static_cmd(message: types.Message):
    if message.from_user.username != ADMIN_USERNAME:
        return await message.answer("❌ Нет доступа.")
    if not scripts:
        return await message.answer("📭 Скриптов нет.")
    
    kb = InlineKeyboardBuilder()
    for key, s in scripts.items():
        kb.button(text=s["name"], callback_data=f"stat_{key}")
    kb.adjust(1)
    await message.answer("📊 Выбери скрипт для просмотра статистики:", reply_markup=kb.as_markup())

@dp.callback_query(F.data.startswith("stat_"))
async def show_stat(callback: types.CallbackQuery):
    key = callback.data.split("_", 1)[1]
    s = scripts.get(key)
    if not s:
        return await callback.answer("❌ Скрипт не найден.", show_alert=True)
    count = stats.get(key, {}).get("count", 0)
    await callback.message.edit_text(
        f"📈 Статистика скрипта:\n\n"
        f"📜 Название: {s['name']}\n"
        f"💬 Скрипт: {s['text']}\n\n"
        f"👥 Всего получили: {count}"
    )

# === ПОЛЬЗОВАТЕЛЬ: /start ===
@dp.message(Command("start"))
async def start_cmd(message: types.Message):
    args = message.text.split()
    
    if len(args) == 1:
        await message.answer(
            "Привет 🙌, это бот для получения скриптов канала @PricklyScripts, "
            "для того чтобы получить скрипт, перейди по ссылке для получения скрипта, "
            "ссылка есть на канале @PricklyScripts ✅"
        )
        return

    key = args[1]
    if key not in scripts:
        return await message.answer("❌ Неверная или устаревшая ссылка.")

    script = scripts[key]

    if not channels:
        await message.answer(script["text"])
        stats[key]["count"] += 1
        save_json(STATS_FILE, stats)
        return

    kb = InlineKeyboardBuilder()
    for ch in channels:
        kb.button(text=f"📢 {ch}", url=f"https://t.me/{ch[1:]}")
    kb.button(text="✅ Проверить подписку", callback_data=f"check_{key}")
    kb.adjust(1)
    
    await message.answer(
        f"💎 Чтобы получить скрипт <b>{script['name']}</b>, подпишись на каналы ниже:",
        parse_mode="HTML",
        reply_markup=kb.as_markup()
    )

# === ПРОВЕРКА ПОДПИСОК ===
@dp.callback_query(F.data.startswith("check_"))
async def check_callback(callback: types.CallbackQuery):
    key = callback.data.split("_", 1)[1]
    script = scripts.get(key)
    if not script:
        return await callback.answer("❌ Скрипт не найден.", show_alert=True)
    user_id = callback.from_user.id

    if await check_subs(user_id):
        await callback.message.edit_text(
            f"🎉 Отлично! Ты подписан на все каналы.\n\n"
            f"Вот твой скрипт <b>{script['name']}</b>:\n\n"
            f"<code>{script['text']}</code>",
            parse_mode="HTML"
        )
        stats[key]["count"] += 1
        save_json(STATS_FILE, stats)

        for ch in channels:
            try:
                member = await bot.get_chat_member(ch, user_id)
                if member.status in ["member", "administrator", "creator"]:
                    subs_stats[ch] = subs_stats.get(ch, 0) + 1
            except:
                continue
        save_json(SUBS_FILE, subs_stats)

    else:
        await callback.answer("⚠️ Вы не подписались на все каналы!", show_alert=True)

# === АДМИН: скрытая команда /setupadd ===
@dp.message(Command("setupadd"))
async def setupadd_cmd(message: types.Message):
    if message.from_user.username != ADMIN_USERNAME:
        return

    commands_info = {
        "/addchannel": "Добавить канал для подписки",
        "/delchannel @канал": "Удалить канал из обязательных подписок",
        "/addscript": "Добавить новый скрипт",
        "/seescripts": "Посмотреть все скрипты",
        "/static": "Посмотреть статистику скриптов",
        "/delscript <ключ>": "Удалить скрипт по ключу",
        "/substats": "Посмотреть статистику подписок пользователей на каналы",
        "/setupadd": "Показать все команды для админа"
    }

    text = "🔒 Все команды бота для администратора:\n\n"
    for cmd, desc in commands_info.items():
        text += f"{cmd} - {desc}\n"
    
    await message.answer(text)

# === АДМИН: удалить скрипт ===
@dp.message(Command("delscript"))
async def delete_script(message: types.Message):
    if message.from_user.username != ADMIN_USERNAME:
        return await message.answer("❌ У вас нет доступа.")
    
    args = message.text.split()
    if len(args) != 2:
        return await message.answer("⚠️ Использование: /delscript <ключ>")

    key = args[1]
    if key not in scripts:
        return await message.answer("❌ Скрипт с таким ключом не найден.")

    name = scripts[key]["name"]
    del scripts[key]
    if key in stats:
        del stats[key]
    save_json(SCRIPTS_FILE, scripts)
    save_json(STATS_FILE, stats)
    await message.answer(f"✅ Скрипт '{name}' удалён!")

# === АДМИН: статистика подписок по каналам ===
@dp.message(Command("substats"))
async def subs_stats_cmd(message: types.Message):
    if message.from_user.username != ADMIN_USERNAME:
        return await message.answer("❌ У вас нет доступа.")
    
    if not channels:
        return await message.answer("⚠️ Каналы не добавлены.")
    
    text = "📊 Статистика подписок по каналам:\n\n"
    for ch in channels:
        count = subs_stats.get(ch, 0)
        text += f"{ch} - Подписалось пользователей: {count}\n"
    
    await message.answer(text)

# === ЗАПУСК БОТА ===
async def main():
    print("✅ Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
