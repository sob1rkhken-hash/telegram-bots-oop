import asyncio
import html
import os
import re
import sqlite3
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT2_TOKEN")
DB_NAME = "arizalar.db"
dp = Dispatcher()

XIZMAT_TURLARI = [
    "💻 Texnik yordam",
    "🔐 Kiberxavfsizlik auditi",
    "📄 Ma'lumotnoma olish",
    "🎓 O'quv maslahati",
]


def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS arizalar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                fish TEXT NOT NULL,
                telefon TEXT NOT NULL,
                xizmat_turi TEXT NOT NULL,
                izoh TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT '⏳ Ko''rib chiqilmoqda',
                sana TEXT NOT NULL
            )
        """)


class ArizaFSM(StatesGroup):
    fish = State()
    telefon = State()
    xizmat_turi = State()
    izoh = State()
    tasdiqlash = State()


def asosiy_menyu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📝 Ariza qoldirish"), KeyboardButton(text="📋 Mening arizalarim")],
            [KeyboardButton(text="📊 Statistika"), KeyboardButton(text="🗑️ Oxirgi arizani bekor qilish")],
            [KeyboardButton(text="ℹ️ Yordam")],
        ],
        resize_keyboard=True,
    )


def bekor_kb():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Bekor qilish")]],
        resize_keyboard=True,
    )


def telefon_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Telefon raqamni ulashish", request_contact=True)],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
    )


def xizmatlar_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=XIZMAT_TURLARI[0]), KeyboardButton(text=XIZMAT_TURLARI[1])],
            [KeyboardButton(text=XIZMAT_TURLARI[2]), KeyboardButton(text=XIZMAT_TURLARI[3])],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
    )


def tasdiqlash_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ Tasdiqlash va yuborish")],
            [KeyboardButton(text="🔄 Qayta to'ldirish"), KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
    )


@dp.message(CommandStart())
async def cmd_start(m: Message, state: FSMContext):
    await state.clear()
    await m.answer(
        f"Assalomu alaykum, <b>{html.escape(m.from_user.full_name)}</b>!\n\n"
        "🏛 <b>Elektron Murojaat va Xizmatlar Portali</b>\n"
        "Arxitektura: <i>Stateful FSM (5 bosqich) + SQLite MB</i>\n\n"
        "Kerakli bo'limni pastki menyudan tanlang:",
        reply_markup=asosiy_menyu(),
        parse_mode="HTML",
    )


@dp.message(Command("help"))
@dp.message(F.text == "ℹ️ Yordam")
async def cmd_help(m: Message):
    await m.answer(
        "ℹ️ <b>Portal imkoniyatlari:</b>\n"
        "• <b>📝 Ariza qoldirish</b> — validatsiya va tasdiqlashga ega 5 bosqichli FSM\n"
        "• <b>📋 Mening arizalarim</b> — SQLite bazasidagi murojaatlar holati\n"
        "• <b>📊 Statistika</b> — xizmat turlari bo'yicha umumiy tahlil\n"
        "• <b>🗑️ Oxirgi arizani bekor qilish</b> — bazadan oxirgi murojaatni o'chirish",
        reply_markup=asosiy_menyu(),
        parse_mode="HTML",
    )


@dp.message(F.text == "❌ Bekor qilish")
async def cancel_fsm(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("🚫 Jarayon bekor qilindi. Asosiy menyudasiz:", reply_markup=asosiy_menyu())


# --- 1-BOSQICH: F.I.Sh. ---
@dp.message(F.text.in_({"📝 Ariza qoldirish", "🔄 Qayta to'ldirish"}))
async def start_ariza(m: Message, state: FSMContext):
    await state.set_state(ArizaFSM.fish)
    await m.answer(
        "<b>1/5-bosqich.</b> Familiya va ismingizni kiriting\n"
        "<i>(Masalan: Xojamqulov Sobir)</i>:",
        reply_markup=bekor_kb(),
        parse_mode="HTML",
    )


@dp.message(ArizaFSM.fish, F.text)
async def process_fish(m: Message, state: FSMContext):
    fish = m.text.strip()
    if len(fish.split()) < 2 or any(ch.isdigit() for ch in fish):
        await m.answer("⚠️ Iltimos, familiya va ismingizni to'liq yozing (raqamlarsiz, kamida 2 ta so'z):")
        return
    await state.update_data(fish=fish)
    await state.set_state(ArizaFSM.telefon)
    await m.answer(
        "<b>2/5-bosqich.</b> Telefon raqamingizni tugma orqali ulashing yoki <code>+998901234567</code> ko'rinishida yozing:",
        reply_markup=telefon_kb(),
        parse_mode="HTML",
    )


# --- 2-BOSQICH: TELEFON ---
@dp.message(ArizaFSM.telefon)
async def process_telefon(m: Message, state: FSMContext):
    if m.contact:
        raqam = m.contact.phone_number
        if not raqam.startswith("+"):
            raqam = f"+{raqam}"
    elif m.text:
        toza = re.sub(r"[\s\-()]", "", m.text.strip())
        if not re.fullmatch(r"\+?\d{9,13}", toza):
            await m.answer("⚠️ Noto'g'ri raqam formati. Namuna: <code>+998901234567</code>", parse_mode="HTML")
            return
        raqam = toza if toza.startswith("+") else f"+{toza}"
    else:
        await m.answer("⚠️ Telefon raqamini matn yoki tugma orqali yuboring.")
        return

    await state.update_data(telefon=raqam)
    await state.set_state(ArizaFSM.xizmat_turi)
    await m.answer("<b>3/5-bosqich.</b> Kerakli xizmat yo'nalishini tanlang:", reply_markup=xizmatlar_kb(), parse_mode="HTML")


# --- 3-BOSQICH: XIZMAT TURI ---
@dp.message(ArizaFSM.xizmat_turi, F.text)
async def process_xizmat(m: Message, state: FSMContext):
    if m.text not in XIZMAT_TURLARI:
        await m.answer("⚠️ Iltimos, quyidagi tugmalardan birini tanlang:", reply_markup=xizmatlar_kb())
        return
    await state.update_data(xizmat_turi=m.text)
    await state.set_state(ArizaFSM.izoh)
    await m.answer(
        "<b>4/5-bosqich.</b> Murojaat mazmunini batafsil yozing <i>(kamida 10 ta belgi)</i>:",
        reply_markup=bekor_kb(),
        parse_mode="HTML",
    )


# --- 4-BOSQICH: IZOH ---
@dp.message(ArizaFSM.izoh, F.text)
async def process_izoh(m: Message, state: FSMContext):
    izoh = m.text.strip()
    if len(izoh) < 10:
        await m.answer("⚠️ Murojaat matni juda qisqa. Kamida 10 ta belgi kiriting:")
        return

    await state.update_data(izoh=izoh)
    malumot = await state.get_data()
    await state.set_state(ArizaFSM.tasdiqlash)

    preview = (
        "<b>5/5-bosqich. Ma'lumotlarni tekshiring:</b>\n\n"
        f"👤 <b>F.I.Sh.:</b> {html.escape(malumot['fish'])}\n"
        f"📞 <b>Telefon:</b> {html.escape(malumot['telefon'])}\n"
        f"🛠 <b>Xizmat:</b> {html.escape(malumot['xizmat_turi'])}\n"
        f"📝 <b>Izoh:</b> {html.escape(izoh)}\n\n"
        "<i>Barcha ma'lumotlar to'g'ri bo'lsa, tasdiqlang:</i>"
    )
    await m.answer(preview, reply_markup=tasdiqlash_kb(), parse_mode="HTML")


# --- 5-BOSQICH: TASDIQLASH VA SQLITE GA YOZISH ---
@dp.message(ArizaFSM.tasdiqlash, F.text == "✅ Tasdiqlash va yuborish")
async def confirm_ariza(m: Message, state: FSMContext):
    malumot = await state.get_data()
    sana = datetime.now().strftime("%Y-%m-%d %H:%M")

    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.execute(
            "INSERT INTO arizalar (user_id, fish, telefon, xizmat_turi, izoh, sana) VALUES (?, ?, ?, ?, ?, ?)",
            (m.from_user.id, malumot["fish"], malumot["telefon"], malumot["xizmat_turi"], malumot["izoh"], sana),
        )
        ariza_id = cur.lastrowid

    await state.clear()
    await m.answer(
        f"✅ <b>Arizangiz #{ariza_id} raqami bilan SQLite bazasiga saqlandi!</b>\n"
        "Holatini <i>«📋 Mening arizalarim»</i> bo'limidan kuzatishingiz mumkin.",
        reply_markup=asosiy_menyu(),
        parse_mode="HTML",
    )


@dp.message(ArizaFSM.tasdiqlash)
async def invalid_confirm(m: Message):
    await m.answer("⚠️ Iltimos, <b>✅ Tasdiqlash va yuborish</b> yoki <b>❌ Bekor qilish</b> tugmasini bosing.", parse_mode="HTML")


# --- BAZADAN O'QISH, STATISTIKA VA O'CHIRISH ---
@dp.message(F.text == "📋 Mening arizalarim")
async def my_arizalar(m: Message):
    with sqlite3.connect(DB_NAME) as conn:
        rows = conn.execute(
            "SELECT id, xizmat_turi, izoh, status, sana FROM arizalar WHERE user_id = ? ORDER BY id DESC LIMIT 5",
            (m.from_user.id,),
        ).fetchall()

    if not rows:
        await m.answer("📭 Sizda hali saqlangan arizalar mavjud emas.", reply_markup=asosiy_menyu())
        return

    javob = ["📋 <b>Oxirgi arizalaringiz (SQLite):</b>\n"]
    for row in rows:
        javob.append(
            f"🆔 <b>#{row[0]}</b> | {html.escape(row[1])}\n"
            f"📝 {html.escape(row[2])}\n"
            f"📌 Holat: <b>{html.escape(row[3])}</b> | 🕒 <i>{row[4]}</i>\n"
        )
    await m.answer("\n".join(javob), reply_markup=asosiy_menyu(), parse_mode="HTML")


@dp.message(F.text == "📊 Statistika")
async def show_stats(m: Message):
    with sqlite3.connect(DB_NAME) as conn:
        jami = conn.execute("SELECT COUNT(*) FROM arizalar").fetchone()[0]
        guruhlar = conn.execute(
            "SELECT xizmat_turi, COUNT(*) FROM arizalar GROUP BY xizmat_turi ORDER BY COUNT(*) DESC"
        ).fetchall()

    if jami == 0:
        await m.answer("📊 Hozircha bazada arizalar mavjud emas.", reply_markup=asosiy_menyu())
        return

    qatorlar = [f"📊 <b>Portal statistikasi (Jami: {jami} ta ariza):</b>\n"]
    for xizmat, soni in guruhlar:
        qatorlar.append(f"• {html.escape(xizmat)}: <b>{soni} ta</b>")
    await m.answer("\n".join(qatorlar), reply_markup=asosiy_menyu(), parse_mode="HTML")


@dp.message(F.text == "🗑️ Oxirgi arizani bekor qilish")
async def delete_last_ariza(m: Message):
    with sqlite3.connect(DB_NAME) as conn:
        row = conn.execute(
            "SELECT id, xizmat_turi FROM arizalar WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (m.from_user.id,),
        ).fetchone()
        if not row:
            await m.answer("📭 O'chirish uchun ariza topilmadi.", reply_markup=asosiy_menyu())
            return
        conn.execute("DELETE FROM arizalar WHERE id = ?", (row[0],))

    await m.answer(
        f"🗑️ <b>#{row[0]}</b> raqamli ariza ({html.escape(row[1])}) bazadan o'chirildi.",
        reply_markup=asosiy_menyu(),
        parse_mode="HTML",
    )


async def main():
    if not TOKEN:
        raise ValueError("BOT2_TOKEN topilmadi! .env faylni tekshiring.")
    init_db()
    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())