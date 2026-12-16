import asyncio
import os
from datetime import datetime
import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT1_TOKEN")
dp = Dispatcher()

SHAHARLAR = {
    "tashkent": ("Toshkent", 41.2995, 69.2401),
    "samarkand": ("Samarqand", 39.6542, 66.9597),
    "bukhara": ("Buxoro", 39.7747, 64.4286),
}


def asosiy_menyu():
    kb = InlineKeyboardBuilder()
    kb.button(text="📊 Umumiy Svodka (Parallel API)", callback_data="api:summary")
    kb.button(text="💱 Valyuta kurslari va Konvertor", callback_data="api:currency")
    kb.button(text="🌤 Shaharlar ob-havosi", callback_data="weather:tashkent")
    kb.button(text="₿ Kriptovalyuta bozori", callback_data="api:crypto")
    kb.adjust(1)
    return kb.as_markup()


def valyuta_menyu():
    kb = InlineKeyboardBuilder()
    kb.button(text="💵 $100 → UZS", callback_data="conv:100")
    kb.button(text="💵 $500 → UZS", callback_data="conv:500")
    kb.button(text="💵 $1000 → UZS", callback_data="conv:1000")
    kb.button(text="🔄 Yangilash", callback_data="api:currency")
    kb.button(text="🔙 Asosiy menyu", callback_data="menu:main")
    kb.adjust(3, 1, 1)
    return kb.as_markup()


def obhavo_menyu(tanlangan: str):
    kb = InlineKeyboardBuilder()
    for kod, (nomi, _, _) in SHAHARLAR.items():
        belgi = "✅ " if kod == tanlangan else ""
        kb.button(text=f"{belgi}{nomi}", callback_data=f"weather:{kod}")
    kb.button(text="🔙 Asosiy menyu", callback_data="menu:main")
    kb.adjust(3, 1)
    return kb.as_markup()


def orqaga_menyu(yangilash_cb: str):
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄 Yangilash", callback_data=yangilash_cb)
    kb.button(text="🔙 Asosiy menyu", callback_data="menu:main")
    kb.adjust(2)
    return kb.as_markup()


async def safe_edit(c: CallbackQuery, text: str, reply_markup):
    try:
        await c.message.edit_text(text, reply_markup=reply_markup, parse_mode="HTML")
    except TelegramBadRequest as e:
        if "message is not modified" not in str(e):
            raise


async def fetch_json(session: aiohttp.ClientSession, url: str):
    async with session.get(url) as resp:
        resp.raise_for_status()
        return await resp.json()


@dp.message(CommandStart())
async def cmd_start(m: Message):
    await m.answer(
        f"Assalomu alaykum, <b>{m.from_user.full_name}</b>!\n\n"
        "🌐 <b>Axborot-integratsion monitoring boti</b>\n"
        "Arxitektura: <i>Stateless (bazasiz) + Async REST API</i>\n\n"
        "Real vaqt ma'lumotlarini olish uchun bo'limni tanlang:",
        reply_markup=asosiy_menyu(),
        parse_mode="HTML",
    )


@dp.message(Command("help"))
async def cmd_help(m: Message):
    await m.answer(
        "ℹ️ <b>Texnik ma'lumotnoma:</b>\n"
        "• Holat boshqaruvi: Stateless (parametrlar callback_data orqali uzatiladi)\n"
        "• API manbalari: O'zR Markaziy banki, Open-Meteo, CoinGecko\n"
        "• Parallel yuklash: asyncio.gather() mexanizmi",
        reply_markup=asosiy_menyu(),
        parse_mode="HTML",
    )


@dp.callback_query(F.data == "menu:main")
async def back_to_main(c: CallbackQuery):
    await safe_edit(
        c,
        "🌐 <b>Axborot-integratsion monitoring boti</b>\nKerakli bo'limni tanlang:",
        asosiy_menyu(),
    )
    await c.answer()


@dp.callback_query(F.data == "api:summary")
async def get_summary(c: CallbackQuery):
    await c.answer("3 ta API dan parallel yuklanmoqda...")
    timeout = aiohttp.ClientTimeout(total=8)
    cbu_url = "https://cbu.uz/uz/arkhiv-kursov-valyut/json/"
    meteo_url = "https://api.open-meteo.com/v1/forecast?latitude=41.2995&longitude=69.2401&current_weather=true"
    crypto_url = "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=usd"

    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            cbu_data, meteo_data, crypto_data = await asyncio.gather(
                fetch_json(session, cbu_url),
                fetch_json(session, meteo_url),
                fetch_json(session, crypto_url),
            )

        usd = next(x for x in cbu_data if x["Ccy"] == "USD")
        temp = meteo_data["current_weather"]["temperature"]
        btc = crypto_data["bitcoin"]["usd"]
        vaqt = datetime.now().strftime("%H:%M:%S")

        matn = (
            f"📊 <b>Tezkor Umumiy Svodka</b> <i>({vaqt})</i>\n\n"
            f"💵 <b>USD kursi:</b> {usd['Rate']} so'm ({usd['Diff']})\n"
            f"🌤 <b>Toshkent ob-havosi:</b> {temp} °C\n"
            f"₿ <b>Bitcoin (BTC):</b> ${btc:,}\n\n"
            "<i>Barcha ma'lumotlar asyncio.gather() orqali parallel olindi.</i>"
        )
        await safe_edit(c, matn, orqaga_menyu("api:summary"))
    except Exception:
        await safe_edit(c, "⚠️ Tashqi API serverlaridan birida uzilish yuz berdi.", orqaga_menyu("api:summary"))


@dp.callback_query(F.data == "api:currency")
async def get_currency(c: CallbackQuery):
    timeout = aiohttp.ClientTimeout(total=8)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            data = await fetch_json(session, "https://cbu.uz/uz/arkhiv-kursov-valyut/json/")

        tanlangan = [x for x in data if x["Ccy"] in ("USD", "EUR", "RUB")]
        sana = tanlangan[0]["Date"]
        qatorlar = [f"💱 <b>Markaziy bank kurslari ({sana}):</b>\n"]
        for item in tanlangan:
            belgi = "📈" if not item["Diff"].startswith("-") else "📉"
            qatorlar.append(f"{belgi} 1 {item['Ccy']} ({item['CcyNm_UZ']}): <b>{item['Rate']} so'm</b> ({item['Diff']})")
        qatorlar.append("\n<i>Tezkor hisoblash uchun summani tanlang:</i>")
        await safe_edit(c, "\n".join(qatorlar), valyuta_menyu())
    except Exception:
        await safe_edit(c, "⚠️ Markaziy bank API bilan bog'lanishda xatolik.", orqaga_menyu("api:currency"))
    await c.answer()


@dp.callback_query(F.data.startswith("conv:"))
async def convert_usd(c: CallbackQuery):
    miqdor = int(c.data.split(":")[1])
    timeout = aiohttp.ClientTimeout(total=8)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            data = await fetch_json(session, "https://cbu.uz/uz/arkhiv-kursov-valyut/json/")
        usd = next(x for x in data if x["Ccy"] == "USD")
        kurs = float(usd["Rate"])
        natija = miqdor * kurs
        matn = (
            "🧮 <b>Stateless Valyuta Konvertori</b>\n\n"
            f"• Miqdor: <b>${miqdor:,} USD</b>\n"
            f"• Joriy MB kursi: <b>{kurs:,.2f} so'm</b>\n"
            f"• Natija: <b>{natija:,.2f} so'm</b>\n\n"
            "<i>Izoh: Miqdor bazada emas, callback_data ichida uzatildi.</i>"
        )
        await safe_edit(c, matn, valyuta_menyu())
    except Exception:
        await safe_edit(c, "⚠️ Konvertatsiya vaqtida xatolik yuz berdi.", valyuta_menyu())
    await c.answer()


@dp.callback_query(F.data.startswith("weather:"))
async def get_weather(c: CallbackQuery):
    kod = c.data.split(":")[1]
    nomi, lat, lon = SHAHARLAR.get(kod, SHAHARLAR["tashkent"])
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true"
    timeout = aiohttp.ClientTimeout(total=8)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            data = await fetch_json(session, url)
        ob = data["current_weather"]
        matn = (
            f"🌤 <b>{nomi} shahri ob-havosi (real vaqt):</b>\n\n"
            f"• Harorat: <b>{ob['temperature']} °C</b>\n"
            f"• Shamol tezligi: <b>{ob['windspeed']} km/soat</b>\n"
            f"• Koord: <code>{lat}, {lon}</code>\n"
            f"• API vaqti: <code>{ob['time']}</code>"
        )
        await safe_edit(c, matn, obhavo_menyu(kod))
    except Exception:
        await safe_edit(c, "⚠️ Ob-havo ma'lumotini olishda xatolik yuz berdi.", obhavo_menyu(kod))
    await c.answer()


@dp.callback_query(F.data == "api:crypto")
async def get_crypto(c: CallbackQuery):
    url = "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum,the-open-network&vs_currencies=usd"
    timeout = aiohttp.ClientTimeout(total=8)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            data = await fetch_json(session, url)
        matn = (
            "₿ <b>Kriptovalyuta bozori (CoinGecko API):</b>\n\n"
            f"• Bitcoin (BTC): <b>${data['bitcoin']['usd']:,}</b>\n"
            f"• Ethereum (ETH): <b>${data['ethereum']['usd']:,}</b>\n"
            f"• Toncoin (TON): <b>${data['the-open-network']['usd']:,}</b>"
        )
        await safe_edit(c, matn, orqaga_menyu("api:crypto"))
    except Exception:
        await safe_edit(c, "⚠️ Kripto API bilan bog'lanishda xatolik.", orqaga_menyu("api:crypto"))
    await c.answer()


async def main():
    if not TOKEN:
        raise ValueError("BOT1_TOKEN topilmadi! .env faylni tekshiring.")
    bot = Bot(token=TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())