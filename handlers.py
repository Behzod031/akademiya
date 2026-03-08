import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from aiogram import Router, Bot, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from states import Form
from keyboards import phone_keyboard, remove_keyboard
from sheets import append_client
from config import GROUP_CHAT_ID

logger = logging.getLogger(__name__)
router = Router()

_executor = ThreadPoolExecutor(max_workers=3)


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 Xush kelibsiz!\n\n"
        "Ismingizni kiriting:",
        reply_markup=remove_keyboard(),
    )
    await state.set_state(Form.waiting_for_name)


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "❌ Bekor qilindi.\n\nQayta boshlash uchun /start ni bosing.",
        reply_markup=remove_keyboard(),
    )


@router.message(Form.waiting_for_name, F.text)
async def process_name(message: Message, state: FSMContext):
    name = message.text.strip()

    if len(name) < 2:
        await message.answer("⚠️ Ism juda qisqa. Qaytadan kiriting:")
        return

    await state.update_data(name=name)
    await message.answer(
        f"✅ Rahmat, {name}!\n\n"
        "Telefon raqamingizni yuboring.\n"
        "Pastdagi tugmani bosing yoki qo'lda kiriting (masalan: +998901234567):",
        reply_markup=phone_keyboard(),
    )
    await state.set_state(Form.waiting_for_phone)


@router.message(Form.waiting_for_phone, F.contact)
async def process_phone_contact(message: Message, state: FSMContext, bot: Bot):
    phone = message.contact.phone_number
    if not phone.startswith("+"):
        phone = "+" + phone
    await _save_and_notify(message, state, bot, phone)


@router.message(Form.waiting_for_phone, F.text)
async def process_phone_text(message: Message, state: FSMContext, bot: Bot):
    phone = message.text.strip()

    digits = phone.replace("+", "").replace(" ", "").replace("-", "")
    if not digits.isdigit() or len(digits) < 7:
        await message.answer(
            "⚠️ Telefon raqam noto'g'ri. Raqamni to'g'ri formatda kiriting\n"
            "Masalan: +998901234567"
        )
        return

    await _save_and_notify(message, state, bot, phone)


async def _save_and_notify(message: Message, state: FSMContext, bot: Bot, phone: str):
    data = await state.get_data()
    name = data.get("name", "—")
    user = message.from_user
    user_id = user.id
    username = f"@{user.username}" if user.username else "—"

    await state.clear()

    # Мгновенный ответ пользователю — без статусов бэкенда
    await message.answer(
        f"🎉 Rahmat, {name}!\n\n"
        "Ma'lumotlaringiz qabul qilindi.",
        reply_markup=remove_keyboard(),
    )

    # Фоновые задачи — пользователь их не видит
    asyncio.create_task(
        _background_tasks(bot, name, phone, user_id, username)
    )


async def _background_tasks(bot: Bot, name: str, phone: str, user_id: int, username: str):
    loop = asyncio.get_event_loop()

    sheets_task = loop.run_in_executor(
        _executor,
        append_client, name, phone, user_id, username
    )
    group_task = _send_to_group(bot, name, phone, user_id, username)

    sheets_ok, group_ok = await asyncio.gather(sheets_task, group_task)

    if not sheets_ok:
        logger.warning(f"Sheets xatosi: {name} | {phone}")
    if not group_ok:
        logger.warning(f"Guruhga yuborish xatosi: {name}")


async def _send_to_group(bot: Bot, name: str, phone: str, user_id: int, username: str) -> bool:
    text = (
        "🆕 Yangi ariza!\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        f"👤 Ism: {name}\n"
        f"📱 Telefon: {phone}\n"
        f"🆔 Telegram ID: {user_id}\n"
        f"📛 Username: {username}"
    )
    try:
        await bot.send_message(chat_id=GROUP_CHAT_ID, text=text)
        return True
    except Exception as e:
        logger.error(f"Guruhga yuborish xatosi: {e}")
        return False


@router.message()
async def fallback(message: Message):
    await message.answer(
        "Boshlash uchun /start ni bosing."
    )