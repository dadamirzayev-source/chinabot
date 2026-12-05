"""
Telegram-бот для приёма заказов на товары из Китая.
Языки: узбекский (uz) и русский (ru).
Библиотека: aiogram 3.x, база данных: SQLite.
"""
import asyncio
import csv
import io
import logging
import os
import sqlite3
from datetime import datetime

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BotCommand,
    BotCommandScopeChat,
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

# ---------------------------------------------------------------- настройки
try:
    from dotenv import load_dotenv  # читает файл .env
    load_dotenv()
except ImportError:
    pass

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
# ID вашего чата или группы, куда приходят заказы (можно несколько через запятую)
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x]
ADMIN_CHAT_ID = int(os.getenv("ADMIN_CHAT_ID", ADMIN_IDS[0] if ADMIN_IDS else 0))
MANAGER_CONTACT = os.getenv("MANAGER_CONTACT", "@your_username")
DB_PATH = os.getenv("DB_PATH", "orders.db")

logging.basicConfig(level=logging.INFO)

# ---------------------------------------------------------------- тексты
T = {
    "choose_lang": (
        "🇺🇿 Assalomu alaykum! Qaysi tilda muloqot qilamiz?\n"
        "🇷🇺 Здравствуйте! На каком языке будем общаться?"
    ),
    "lang_set": {
        "uz": "✅ Til: O'zbekcha. Tilni istalgan vaqtda «🌐 Til» tugmasi yoki /lang buyrug'i orqali o'zgartirishingiz mumkin.",
        "ru": "✅ Язык: русский. Сменить язык можно в любой момент кнопкой «🌐 Язык» или командой /lang.",
    },
    "menu": {
        "uz": "Asosiy menyu. Xitoydan istalgan tovarni buyurtma qiling — biz topamiz, kelishamiz va yetkazib beramiz.",
        "ru": "Главное меню. Закажите любой товар из Китая — мы найдём, договоримся и доставим.",
    },
    "btn_new": {"uz": "🛒 Yangi buyurtma", "ru": "🛒 Новый заказ"},
    "btn_my": {"uz": "📦 Mening buyurtmalarim", "ru": "📦 Мои заказы"},
    "btn_contact": {"uz": "☎️ Aloqa", "ru": "☎️ Связь"},
    "btn_lang": {"uz": "🌐 Til", "ru": "🌐 Язык"},
    "btn_cancel": {"uz": "❌ Bekor qilish", "ru": "❌ Отмена"},
    "btn_skip": {"uz": "⏭ O'tkazib yuborish", "ru": "⏭ Пропустить"},
    "btn_phone": {"uz": "📱 Raqamni yuborish", "ru": "📱 Отправить номер"},
    "ask_product": {
        "uz": "1/4. Tovarning rasmini yoki havolasini yuboring.",
        "ru": "1/4. Пришлите фото или ссылку на товар.",
    },
    "ask_details": {
        "uz": "2/4. Tafsilotlarni yozing yoki 🎤 ovozli xabar yuboring: o'lcham, rang, model va boshqa talablar.",
        "ru": "2/4. Опишите детали текстом или отправьте 🎤 голосовое сообщение: размер, цвет, модель и другие пожелания.",
    },
    "ask_qty": {"uz": "3/4. Nechta dona kerak? (raqam bilan)", "ru": "3/4. Сколько штук нужно? (цифрой)"},
    "bad_qty": {"uz": "Iltimos, raqam kiriting, masalan: 5", "ru": "Пожалуйста, введите число, например: 5"},
    "ask_phone": {
        "uz": "4/4. Telefon raqamingizni yuboring (tugmani bosing yoki yozing).",
        "ru": "4/4. Отправьте номер телефона (кнопкой или текстом).",
    },
    "confirm": {"uz": "Buyurtmani tekshiring:", "ru": "Проверьте заказ:"},
    "btn_send": {"uz": "✅ Yuborish", "ru": "✅ Отправить"},
    "sent": {
        "uz": "✅ Buyurtma №{id} qabul qilindi! Tez orada narxni hisoblab, sizga yozamiz.",
        "ru": "✅ Заказ №{id} принят! Скоро рассчитаем цену и напишем вам.",
    },
    "cancelled": {"uz": "Bekor qilindi.", "ru": "Отменено."},
    "no_orders": {"uz": "Sizda hali buyurtmalar yo'q.", "ru": "У вас пока нет заказов."},
    "contact": {"uz": "Menejer: {c}", "ru": "Менеджер: {c}"},
    "price_offer": {
        "uz": "💰 Buyurtma №{id} narxi:\n\n{price}\n\nRozimisiz?",
        "ru": "💰 Цена по заказу №{id}:\n\n{price}\n\nСогласны?",
    },
    "btn_accept": {"uz": "✅ Roziman", "ru": "✅ Согласен"},
    "btn_reject": {"uz": "❌ Rad etaman", "ru": "❌ Отказываюсь"},
    "accepted": {
        "uz": "Rahmat! Menejer to'lov bo'yicha siz bilan bog'lanadi.",
        "ru": "Спасибо! Менеджер свяжется с вами по оплате.",
    },
    "rejected": {"uz": "Tushunarli, buyurtma bekor qilindi.", "ru": "Понятно, заказ отменён."},
    "status_changed": {
        "uz": "📦 Buyurtma №{id} holati: {status}",
        "ru": "📦 Статус заказа №{id}: {status}",
    },
    "btn_report": {"uz": "📊 Hisobot", "ru": "📊 Отчёт"},
    "rep_title": {"uz": "📊 Buyurtmalar hisoboti (holat bo'yicha)", "ru": "📊 Отчёт по заказам (по статусам)"},
    "rep_total": {"uz": "Jami", "ru": "Всего"},
    "rep_hint": {"uz": "Ro'yxatni ko'rish uchun holatni tanlang:", "ru": "Выберите статус, чтобы увидеть список:"},
    "rep_empty": {"uz": "Hali buyurtmalar yo'q.", "ru": "Заказов пока нет."},
    "rep_open": {"uz": "Buyurtmani ochish uchun raqamini bosing (masalan /o15).", "ru": "Чтобы открыть заказ, нажмите его номер (например /o15)."},
    "rep_none": {"uz": "Bu holatda buyurtma yo'q.", "ru": "Заказов с этим статусом нет."},
    "rep_more": {"uz": "… yana {n} ta", "ru": "… и ещё {n}"},
    "rep_back": {"uz": "⬅️ Hisobotga qaytish", "ru": "⬅️ Назад к отчёту"},
    "rep_pcs": {"uz": "dona", "ru": "шт"},
    "f_product": {"uz": "Tovar", "ru": "Товар"},
    "f_details": {"uz": "Tafsilotlar", "ru": "Детали"},
    "f_qty": {"uz": "Soni", "ru": "Кол-во"},
    "f_phone": {"uz": "Telefon", "ru": "Телефон"},
    "photo": {"uz": "(rasm)", "ru": "(фото)"},
    "voice_mark": {"uz": "🎤 ovozli xabar", "ru": "🎤 голосовое сообщение"},
    "voice_more": {
        "uz": "🎤 Qabul qilindi. Xohlasangiz, yana yozing yoki davom etish uchun «⏭ O'tkazib yuborish» tugmasini bosing.",
        "ru": "🎤 Принято. Можете добавить текст или нажмите «⏭ Пропустить», чтобы продолжить.",
    },
    "voice_sent": {
        "uz": "🎤 Ovozli xabaringiz menejerga yuborildi.",
        "ru": "🎤 Ваше голосовое сообщение передано менеджеру.",
    },
}

STATUSES = {
    "new": {"uz": "🆕 Yangi", "ru": "🆕 Новый"},
    "priced": {"uz": "💰 Narx yuborildi", "ru": "💰 Цена отправлена"},
    "accepted": {"uz": "👍 Mijoz rozi", "ru": "👍 Клиент согласен"},
    "paid": {"uz": "💳 To'landi", "ru": "💳 Оплачен"},
    "ordered": {"uz": "🏭 Xitoyda buyurtma qilindi", "ru": "🏭 Заказан в Китае"},
    "shipping": {"uz": "🚚 Yo'lda", "ru": "🚚 В пути"},
    "arrived": {"uz": "📍 Yetib keldi", "ru": "📍 Прибыл"},
    "done": {"uz": "✅ Topshirildi", "ru": "✅ Выдан"},
    "cancelled": {"uz": "❌ Bekor qilindi", "ru": "❌ Отменён"},
}
REPORT_ORDER = ["new", "priced", "accepted", "paid", "ordered", "shipping", "arrived", "done", "cancelled"]
# Статусы, которые админ переключает кнопками
ADMIN_STATUS_BUTTONS = ["paid", "ordered", "shipping", "arrived", "done", "cancelled"]


def t(key: str, lang: str, **kw) -> str:
    return T[key][lang].format(**kw)


# ---------------------------------------------------------------- база данных
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS users(
                user_id INTEGER PRIMARY KEY, lang TEXT, name TEXT, username TEXT)"""
        )
        c.execute(
            """CREATE TABLE IF NOT EXISTS orders(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER, product_text TEXT, photo_id TEXT,
                details TEXT, qty INTEGER, phone TEXT,
                price TEXT, status TEXT DEFAULT 'new',
                created_at TEXT, updated_at TEXT)"""
        )
        # добавляем колонку для голосовых, если база создана старой версией
        cols = [r[1] for r in c.execute("PRAGMA table_info(orders)")]
        if "voice_id" not in cols:
            c.execute("ALTER TABLE orders ADD COLUMN voice_id TEXT")


def get_lang(user_id: int) -> str:
    with db() as c:
        row = c.execute("SELECT lang FROM users WHERE user_id=?", (user_id,)).fetchone()
    return row["lang"] if row and row["lang"] else "ru"


def has_lang(user_id: int) -> bool:
    with db() as c:
        row = c.execute("SELECT lang FROM users WHERE user_id=?", (user_id,)).fetchone()
    return bool(row and row["lang"])


def set_user(user_id, lang, name, username):
    with db() as c:
        c.execute(
            """INSERT INTO users(user_id, lang, name, username) VALUES(?,?,?,?)
               ON CONFLICT(user_id) DO UPDATE SET lang=excluded.lang,
               name=excluded.name, username=excluded.username""",
            (user_id, lang, name, username),
        )


def create_order(user_id, data) -> int:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    with db() as c:
        cur = c.execute(
            """INSERT INTO orders(user_id, product_text, photo_id, details, voice_id, qty, phone,
               status, created_at, updated_at) VALUES(?,?,?,?,?,?,?,'new',?,?)""",
            (user_id, data.get("product_text"), data.get("photo_id"), data.get("details"),
             data.get("voice_id"), data.get("qty"), data.get("phone"), now, now),
        )
        return cur.lastrowid


def get_order(order_id):
    with db() as c:
        return c.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()


def update_order(order_id, **fields):
    fields["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    keys = ", ".join(f"{k}=?" for k in fields)
    with db() as c:
        c.execute(f"UPDATE orders SET {keys} WHERE id=?", (*fields.values(), order_id))


# ---------------------------------------------------------------- клавиатуры
def kb_lang():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🇺🇿 O'zbekcha", callback_data="lang:uz"),
        InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
    ]])


def kb_menu(lang, uid=None):
    rows = [
        [KeyboardButton(text=T["btn_new"][lang])],
        [KeyboardButton(text=T["btn_my"][lang]), KeyboardButton(text=T["btn_contact"][lang])],
        [KeyboardButton(text=T["btn_lang"][lang])],
    ]
    if uid is not None and is_admin(uid):
        rows.insert(0, [KeyboardButton(text=T["btn_report"][lang])])
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=rows)


def kb_cancel(lang, skip=False):
    rows = []
    if skip:
        rows.append([KeyboardButton(text=T["btn_skip"][lang])])
    rows.append([KeyboardButton(text=T["btn_cancel"][lang])])
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=rows)


def kb_phone(lang):
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
        [KeyboardButton(text=T["btn_phone"][lang], request_contact=True)],
        [KeyboardButton(text=T["btn_cancel"][lang])],
    ])


def kb_confirm(lang):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=T["btn_send"][lang], callback_data="confirm:yes"),
        InlineKeyboardButton(text=T["btn_cancel"][lang], callback_data="confirm:no"),
    ]])


def kb_admin(order_id):
    rows = [[InlineKeyboardButton(text="💰 Отправить цену", callback_data=f"price:{order_id}")]]
    btns = [
        InlineKeyboardButton(text=STATUSES[s]["ru"], callback_data=f"st:{order_id}:{s}")
        for s in ADMIN_STATUS_BUTTONS
    ]
    rows += [btns[i:i + 2] for i in range(0, len(btns), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def kb_offer(order_id, lang):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=T["btn_accept"][lang], callback_data=f"offer:{order_id}:yes"),
        InlineKeyboardButton(text=T["btn_reject"][lang], callback_data=f"offer:{order_id}:no"),
    ]])


# ---------------------------------------------------------------- состояния
class OrderForm(StatesGroup):
    product = State()
    details = State()
    qty = State()
    phone = State()
    confirm = State()


class AdminPrice(StatesGroup):
    waiting = State()


router = Router()


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def order_summary(data, lang) -> str:
    product = data.get("product_text") or T["photo"][lang]
    details = data.get("details") or ""
    if data.get("voice_id"):
        details = (details + " + " if details else "") + T["voice_mark"][lang]
    return (
        f"• {T['f_product'][lang]}: {product}\n"
        f"• {T['f_details'][lang]}: {details or '—'}\n"
        f"• {T['f_qty'][lang]}: {data.get('qty')}\n"
        f"• {T['f_phone'][lang]}: {data.get('phone')}"
    )


def admin_card(order, user) -> str:
    who = user["name"] if user else ""
    if user and user["username"]:
        who += f" (@{user['username']})"
    status = STATUSES.get(order["status"], {}).get("ru", order["status"])
    return (
        f"📥 Заказ №{order['id']}  [{status}]\n"
        f"Клиент: {who}  id:{order['user_id']}\n"
        f"Телефон: {order['phone']}\n"
        f"Товар: {order['product_text'] or '(фото)'}\n"
        f"Детали: {order['details'] or '—'}" + (" + 🎤 голосовое" if order["voice_id"] else "") + "\n"
        f"Кол-во: {order['qty']}\n"
        f"Цена: {order['price'] or '—'}\n"
        f"Создан: {order['created_at']}"
    )


def get_user(user_id):
    with db() as c:
        return c.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()


# ---------------------------------------------------------------- клиент
@router.message(CommandStart())
async def start(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer(T["choose_lang"], reply_markup=kb_lang())


@router.callback_query(F.data.startswith("lang:"))
async def choose_lang(cb: CallbackQuery):
    lang = cb.data.split(":")[1]
    set_user(cb.from_user.id, lang, cb.from_user.full_name, cb.from_user.username)
    await cb.message.delete()
    await cb.message.answer(t("lang_set", lang))
    await cb.message.answer(t("menu", lang), reply_markup=kb_menu(lang, cb.from_user.id))
    await cb.answer()


@router.message(F.chat.type == "private", lambda m: not has_lang(m.from_user.id) and not is_admin(m.from_user.id))
async def ask_lang_first(msg: Message, state: FSMContext):
    """Новый клиент написал что угодно, не выбрав язык: сначала спрашиваем язык."""
    await state.clear()
    await msg.answer(T["choose_lang"], reply_markup=kb_lang())


@router.message(Command("lang"))
@router.message(F.text.in_({T["btn_lang"]["uz"], T["btn_lang"]["ru"]}))
async def change_lang(msg: Message):
    await msg.answer(T["choose_lang"], reply_markup=kb_lang())


@router.message(F.text.in_({T["btn_cancel"]["uz"], T["btn_cancel"]["ru"]}))
async def cancel(msg: Message, state: FSMContext):
    lang = get_lang(msg.from_user.id)
    await state.clear()
    await msg.answer(t("cancelled", lang), reply_markup=kb_menu(lang, msg.from_user.id))


@router.message(F.text.in_({T["btn_contact"]["uz"], T["btn_contact"]["ru"]}))
async def contact(msg: Message):
    lang = get_lang(msg.from_user.id)
    await msg.answer(t("contact", lang, c=MANAGER_CONTACT))


@router.message(F.text.in_({T["btn_my"]["uz"], T["btn_my"]["ru"]}))
async def my_orders(msg: Message):
    lang = get_lang(msg.from_user.id)
    with db() as c:
        rows = c.execute(
            "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 10", (msg.from_user.id,)
        ).fetchall()
    if not rows:
        await msg.answer(t("no_orders", lang))
        return
    lines = []
    for o in rows:
        status = STATUSES.get(o["status"], {}).get(lang, o["status"])
        name = (o["product_text"] or T["photo"][lang])[:40]
        lines.append(f"№{o['id']} — {name}\n   {status}" + (f" | {o['price']}" if o["price"] else ""))
    await msg.answer("\n\n".join(lines))


@router.message(F.text.in_({T["btn_new"]["uz"], T["btn_new"]["ru"]}))
async def new_order(msg: Message, state: FSMContext):
    lang = get_lang(msg.from_user.id)
    await state.clear()
    await state.set_state(OrderForm.product)
    await msg.answer(t("ask_product", lang), reply_markup=kb_cancel(lang))


@router.message(OrderForm.product)
async def got_product(msg: Message, state: FSMContext):
    lang = get_lang(msg.from_user.id)
    if msg.photo:
        await state.update_data(photo_id=msg.photo[-1].file_id, product_text=msg.caption)
    elif msg.text:
        await state.update_data(product_text=msg.text, photo_id=None)
    else:
        await msg.answer(t("ask_product", lang))
        return
    await state.set_state(OrderForm.details)
    await msg.answer(t("ask_details", lang), reply_markup=kb_cancel(lang, skip=True))


@router.message(OrderForm.details)
async def got_details(msg: Message, state: FSMContext):
    lang = get_lang(msg.from_user.id)
    if msg.voice:
        # голосовое сохраняем и даём возможность дописать текст
        await state.update_data(voice_id=msg.voice.file_id)
        await msg.answer(t("voice_more", lang), reply_markup=kb_cancel(lang, skip=True))
        return
    text = msg.text or msg.caption or ""
    if text == T["btn_skip"][lang]:
        text = ""
    await state.update_data(details=text)
    await state.set_state(OrderForm.qty)
    await msg.answer(t("ask_qty", lang), reply_markup=kb_cancel(lang))


@router.message(OrderForm.qty)
async def got_qty(msg: Message, state: FSMContext):
    lang = get_lang(msg.from_user.id)
    digits = "".join(ch for ch in (msg.text or "") if ch.isdigit())
    if not digits or int(digits) <= 0:
        await msg.answer(t("bad_qty", lang))
        return
    await state.update_data(qty=int(digits))
    await state.set_state(OrderForm.phone)
    await msg.answer(t("ask_phone", lang), reply_markup=kb_phone(lang))


@router.message(OrderForm.phone)
async def got_phone(msg: Message, state: FSMContext):
    lang = get_lang(msg.from_user.id)
    phone = msg.contact.phone_number if msg.contact else (msg.text or "").strip()
    if len("".join(ch for ch in phone if ch.isdigit())) < 7:
        await msg.answer(t("ask_phone", lang))
        return
    await state.update_data(phone=phone)
    await state.set_state(OrderForm.confirm)
    data = await state.get_data()
    await msg.answer("👌", reply_markup=ReplyKeyboardRemove())
    text = f"{t('confirm', lang)}\n\n{order_summary(data, lang)}"
    if data.get("photo_id"):
        await msg.answer_photo(data["photo_id"], caption=text, reply_markup=kb_confirm(lang))
    else:
        await msg.answer(text, reply_markup=kb_confirm(lang))


@router.callback_query(OrderForm.confirm, F.data.startswith("confirm:"))
async def confirm_order(cb: CallbackQuery, state: FSMContext, bot: Bot):
    lang = get_lang(cb.from_user.id)
    await cb.message.edit_reply_markup(reply_markup=None)
    if cb.data == "confirm:no":
        await state.clear()
        await cb.message.answer(t("cancelled", lang), reply_markup=kb_menu(lang, cb.from_user.id))
        await cb.answer()
        return
    data = await state.get_data()
    await state.clear()
    set_user(cb.from_user.id, lang, cb.from_user.full_name, cb.from_user.username)
    order_id = create_order(cb.from_user.id, data)
    await cb.message.answer(t("sent", lang, id=order_id), reply_markup=kb_menu(lang, cb.from_user.id))
    await cb.answer()

    # уведомление администратору
    order = get_order(order_id)
    card = admin_card(order, get_user(cb.from_user.id))
    try:
        if order["photo_id"]:
            await bot.send_photo(ADMIN_CHAT_ID, order["photo_id"], caption=card,
                                 reply_markup=kb_admin(order_id))
        else:
            await bot.send_message(ADMIN_CHAT_ID, card, reply_markup=kb_admin(order_id),
                                   disable_web_page_preview=False)
        if order["voice_id"]:
            await bot.send_voice(ADMIN_CHAT_ID, order["voice_id"],
                                 caption=f"🎤 Голосовое к заказу №{order_id}")
    except Exception as e:  # noqa: BLE001
        logging.error("Не удалось отправить заказ админу: %s", e)


@router.callback_query(F.data.startswith("offer:"))
async def offer_answer(cb: CallbackQuery, bot: Bot):
    _, order_id, answer = cb.data.split(":")
    order_id = int(order_id)
    lang = get_lang(cb.from_user.id)
    order = get_order(order_id)
    if not order or order["user_id"] != cb.from_user.id:
        await cb.answer()
        return
    await cb.message.edit_reply_markup(reply_markup=None)
    if answer == "yes":
        update_order(order_id, status="accepted")
        await cb.message.answer(t("accepted", lang))
        note = f"👍 Клиент СОГЛАСЕН с ценой по заказу №{order_id}. Телефон: {order['phone']}"
    else:
        update_order(order_id, status="cancelled")
        await cb.message.answer(t("rejected", lang))
        note = f"👎 Клиент ОТКАЗАЛСЯ от заказа №{order_id}"
    await bot.send_message(ADMIN_CHAT_ID, note)
    await cb.answer()


# ---------------------------------------------------------------- админ
@router.callback_query(F.data.startswith("price:"))
async def admin_price_start(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        await cb.answer("Нет доступа", show_alert=True)
        return
    order_id = int(cb.data.split(":")[1])
    await state.set_state(AdminPrice.waiting)
    await state.update_data(order_id=order_id)
    await cb.message.answer(
        f"Напишите цену для заказа №{order_id} одним сообщением.\n"
        "Например: 450 000 сум (товар 300 000 + доставка 150 000), срок 15–20 дней.\n"
        "Для отмены: /cancel"
    )
    await cb.answer()


@router.message(Command("cancel"))
async def admin_cancel(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("Отменено.")


@router.message(AdminPrice.waiting)
async def admin_price_send(msg: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    await state.clear()
    order_id = data["order_id"]
    order = get_order(order_id)
    if not order:
        await msg.answer("Заказ не найден.")
        return
    price = msg.text or ""
    update_order(order_id, price=price, status="priced")
    lang = get_lang(order["user_id"])
    try:
        await bot.send_message(order["user_id"], t("price_offer", lang, id=order_id, price=price),
                               reply_markup=kb_offer(order_id, lang))
        await msg.answer(f"✅ Цена отправлена клиенту (заказ №{order_id}).")
    except Exception as e:  # noqa: BLE001
        await msg.answer(f"Не удалось отправить клиенту: {e}")


@router.callback_query(F.data.startswith("st:"))
async def admin_status(cb: CallbackQuery, bot: Bot):
    if not is_admin(cb.from_user.id):
        await cb.answer("Нет доступа", show_alert=True)
        return
    _, order_id, status = cb.data.split(":")
    order_id = int(order_id)
    order = get_order(order_id)
    if not order:
        await cb.answer("Заказ не найден", show_alert=True)
        return
    if order["status"] == status:
        await cb.answer("Этот статус уже стоит")
        return
    update_order(order_id, status=status)
    lang = get_lang(order["user_id"])
    try:
        await bot.send_message(
            order["user_id"],
            t("status_changed", lang, id=order_id, status=STATUSES[status][lang]),
        )
    except Exception as e:  # noqa: BLE001
        logging.warning("Клиент недоступен: %s", e)
    # обновляем карточку заказа у админа
    card = admin_card(get_order(order_id), get_user(order["user_id"]))
    try:
        if cb.message.photo:
            await cb.message.edit_caption(caption=card, reply_markup=kb_admin(order_id))
        else:
            await cb.message.edit_text(card, reply_markup=kb_admin(order_id))
    except Exception:  # noqa: BLE001
        pass
    await cb.answer(f"Статус: {STATUSES[status]['ru']}")


@router.message(Command("orders"))
async def admin_orders(msg: Message):
    """Активные заказы (кроме выданных и отменённых)."""
    if not is_admin(msg.from_user.id):
        return
    with db() as c:
        rows = c.execute(
            "SELECT * FROM orders WHERE status NOT IN ('done','cancelled') ORDER BY id DESC LIMIT 30"
        ).fetchall()
    if not rows:
        await msg.answer("Активных заказов нет.")
        return
    lines = [
        f"№{o['id']} {STATUSES.get(o['status'], {}).get('ru', o['status'])} | "
        f"{(o['product_text'] or '(фото)')[:30]} | {o['phone']}"
        for o in rows
    ]
    await msg.answer("Активные заказы:\n\n" + "\n".join(lines) + "\n\nКарточка заказа: /order 15")


async def send_order_card(msg: Message, order_id: int):
    order = get_order(order_id)
    if not order:
        await msg.answer("Заказ не найден.")
        return
    card = admin_card(order, get_user(order["user_id"]))
    if order["photo_id"]:
        await msg.answer_photo(order["photo_id"], caption=card, reply_markup=kb_admin(order["id"]))
    else:
        await msg.answer(card, reply_markup=kb_admin(order["id"]))
    if order["voice_id"]:
        await msg.answer_voice(order["voice_id"], caption=f"🎤 Голосовое к заказу №{order['id']}")


@router.message(Command("order"))
async def admin_one_order(msg: Message):
    if not is_admin(msg.from_user.id):
        return
    parts = (msg.text or "").split()
    if len(parts) < 2 or not parts[1].isdigit():
        await msg.answer("Пример: /order 15")
        return
    await send_order_card(msg, int(parts[1]))


@router.message(F.text.regexp(r"^/o(\d+)(@\w+)?$"))
async def admin_order_short(msg: Message):
    """Быстрое открытие заказа из отчёта: /o15"""
    if not is_admin(msg.from_user.id):
        return
    await send_order_card(msg, int(msg.text.split("@")[0][2:]))


# ---------------------------------------------------------------- отчёт по статусам
def report_summary(lang):
    with db() as c:
        counts = {r["status"]: r["n"] for r in c.execute(
            "SELECT status, COUNT(*) AS n FROM orders GROUP BY status")}
    total = sum(counts.values())
    if not total:
        return t("rep_empty", lang), None
    lines = [t("rep_title", lang), ""]
    buttons = []
    for s in REPORT_ORDER + [s for s in counts if s not in REPORT_ORDER]:
        n = counts.get(s, 0)
        name = STATUSES.get(s, {}).get(lang, s)
        lines.append(f"{name}: {n}")
        buttons.append(InlineKeyboardButton(text=f"{name} ({n})", callback_data=f"rep:{s}"))
    lines += ["", f"{t('rep_total', lang)}: {total}", "", t("rep_hint", lang)]
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    return "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=rows)


def report_list(status, lang, limit=40):
    with db() as c:
        rows = c.execute(
            "SELECT * FROM orders WHERE status=? ORDER BY id DESC", (status,)).fetchall()
    name = STATUSES.get(status, {}).get(lang, status)
    lines = [f"{name} — {len(rows)}", ""]
    if not rows:
        lines.append(t("rep_none", lang))
    for o in rows[:limit]:
        product = (o["product_text"] or T["photo"][lang]).replace("\n", " ")[:35]
        lines.append(
            f"/o{o['id']} · {product} · {o['qty']} {T['rep_pcs'][lang]} · {o['phone']}"
            + (f" · {o['price']}" if o["price"] else "")
            + f" · {(o['updated_at'] or '')[:10]}"
        )
    if len(rows) > limit:
        lines.append(t("rep_more", lang, n=len(rows) - limit))
    lines += ["", t("rep_open", lang)]
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t("rep_back", lang), callback_data="rep:back")]])
    return "\n".join(lines)[:4000], kb


@router.message(Command("report"))
@router.message(F.text.in_({T["btn_report"]["uz"], T["btn_report"]["ru"]}))
async def admin_report(msg: Message):
    if not is_admin(msg.from_user.id):
        return
    text, kb = report_summary(get_lang(msg.from_user.id))
    await msg.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("rep:"))
async def admin_report_cb(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        await cb.answer("Нет доступа", show_alert=True)
        return
    await cb.answer()  # сразу убираем «часики» на кнопке
    lang = get_lang(cb.from_user.id)
    status = cb.data.split(":", 1)[1]
    try:
        if status == "back":
            text, kb = report_summary(lang)
        else:
            text, kb = report_list(status, lang)
        # список приходит отдельным новым сообщением, отчёт остаётся на месте
        await cb.message.answer(text, reply_markup=kb)
    except Exception as e:  # noqa: BLE001
        logging.exception("Ошибка отчёта")
        await cb.message.answer(f"⚠️ Ошибка отчёта: {e}")


@router.message(Command("export"))
async def admin_export(msg: Message):
    """Выгрузка всех заказов в CSV (открывается в Excel)."""
    if not is_admin(msg.from_user.id):
        return
    with db() as c:
        rows = c.execute(
            """SELECT o.id, o.created_at, u.name, u.username, o.phone, o.product_text,
                      o.details, CASE WHEN o.voice_id IS NULL THEN '' ELSE 'да' END, o.qty, o.price, o.status, o.updated_at
               FROM orders o LEFT JOIN users u ON u.user_id=o.user_id ORDER BY o.id"""
        ).fetchall()
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["№", "Создан", "Клиент", "Username", "Телефон", "Товар", "Детали",
                "Голосовое", "Кол-во", "Цена", "Статус", "Обновлён"])
    for r in rows:
        r = list(r)
        r[10] = STATUSES.get(r[10], {}).get("ru", r[10])
        w.writerow(r)
    data = ("\ufeff" + buf.getvalue()).encode("utf-8")  # BOM, чтобы Excel понял кириллицу
    fname = f"orders_{datetime.now():%Y-%m-%d}.csv"
    await msg.answer_document(BufferedInputFile(data, filename=fname), caption=f"Заказов: {len(rows)}")


@router.message(Command("myid"))
async def my_id(msg: Message):
    await msg.answer(f"Ваш ID: {msg.from_user.id}\nID этого чата: {msg.chat.id}")


@router.message(F.voice)
async def client_voice_anytime(msg: Message, bot: Bot):
    """Голосовое вне оформления заказа: уточнение к последнему заказу, пересылаем менеджеру."""
    if msg.chat.id == ADMIN_CHAT_ID or is_admin(msg.from_user.id):
        return
    lang = get_lang(msg.from_user.id)
    with db() as c:
        last = c.execute(
            "SELECT id FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 1", (msg.from_user.id,)
        ).fetchone()
    who = msg.from_user.full_name + (f" (@{msg.from_user.username})" if msg.from_user.username else "")
    ref = f"к заказу №{last['id']}" if last else "(заказов пока нет)"
    try:
        await bot.send_voice(ADMIN_CHAT_ID, msg.voice.file_id,
                             caption=f"🎤 Уточнение {ref}\nКлиент: {who}  id:{msg.from_user.id}")
        await msg.answer(t("voice_sent", lang))
    except Exception as e:  # noqa: BLE001
        logging.error("Не удалось переслать голосовое: %s", e)


# ---------------------------------------------------------------- запуск
async def main():
    if not BOT_TOKEN:
        raise SystemExit("Укажите BOT_TOKEN в файле .env")
    init_db()
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    # меню команд в Telegram (кнопка «Меню» слева от поля ввода)
    await bot.set_my_commands([
        BotCommand(command="start", description="Начать / Boshlash"),
        BotCommand(command="lang", description="🌐 Сменить язык / Tilni o'zgartirish"),
    ])
    for aid in ADMIN_IDS:  # у администратора в меню есть ещё и команды управления
        try:
            await bot.set_my_commands([
                BotCommand(command="report", description="📊 Отчёт по статусам / Hisobot"),
                BotCommand(command="orders", description="Активные заказы / Faol buyurtmalar"),
                BotCommand(command="export", description="Выгрузка в Excel / Excelga yuklash"),
                BotCommand(command="lang", description="🌐 Язык / Til"),
                BotCommand(command="start", description="Начать / Boshlash"),
            ], scope=BotCommandScopeChat(chat_id=aid))
        except Exception as e:  # noqa: BLE001
            logging.warning("Не удалось задать меню админа %s: %s", aid, e)
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
