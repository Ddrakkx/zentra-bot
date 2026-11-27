from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

NICHE_LABELS = {
    "auto": "СТО / автосервіс",
    "beauty": "Салон краси / барбершоп",
    "clinic": "Клініка / стоматологія",
    "food": "Кавʼярня / пекарня / їжа",
    "shop": "Магазин / шоурум",
    "fitness": "Фітнес / студія",
    "other": "Інша сфера",
}

SERVICE_LABELS = {
    "site": "Сайт",
    "bot": "Telegram-бот",
    "bundle": "Сайт + бот разом",
}

SUBTYPE_OPTIONS = {
    "site": [
        ("landing", "Односторінковий (лендінг)"),
        ("biz", "Повний сайт (кілька розділів)"),
        ("unsure", "Ще не впевнений, порадьте"),
    ],
    "bot": [
        ("booking", "Бот для запису"),
        ("cabinet", "Бот із кабінетом і розподілом заявок"),
        ("unsure", "Ще не впевнений, порадьте"),
    ],
    "bundle": [
        ("basic", "Базовий (1 сторінка + бот запису)"),
        ("biz", "Бізнес (повний сайт + бот із кабінетом)"),
        ("unsure", "Підкажіть оптимальний варіант"),
    ],
}

def get_subtype_label(service: str, code: str) -> str:
    for item_code, label in SUBTYPE_OPTIONS.get(service, ()):
        if item_code == code:
            return label
    return code

BRANCH_LABELS = {
    "1": "1 точка",
    "2_3": "2–3 точки",
    "4_plus": "4+ точок (мережа)",
}

DEMO_LABELS = {
    "yes": "Так, хочу демо за 24 години",
    "no": "Спочатку обговорити деталі",
}


def niche_kb() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=NICHE_LABELS["auto"], callback_data="niche:auto"),
         InlineKeyboardButton(text=NICHE_LABELS["beauty"], callback_data="niche:beauty")],
        [InlineKeyboardButton(text=NICHE_LABELS["clinic"], callback_data="niche:clinic"),
         InlineKeyboardButton(text=NICHE_LABELS["food"], callback_data="niche:food")],
        [InlineKeyboardButton(text=NICHE_LABELS["shop"], callback_data="niche:shop"),
         InlineKeyboardButton(text=NICHE_LABELS["fitness"], callback_data="niche:fitness")],
        [InlineKeyboardButton(text="Інша сфера (написати)", callback_data="niche:other")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def niche_custom_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Назад", callback_data="back:niche")],
    ])


def service_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=SERVICE_LABELS["site"], callback_data="svc:site")],
        [InlineKeyboardButton(text=SERVICE_LABELS["bot"], callback_data="svc:bot")],
        [InlineKeyboardButton(text=SERVICE_LABELS["bundle"], callback_data="svc:bundle")],
        [InlineKeyboardButton(text="← Назад", callback_data="back:niche")],
    ])


def subtype_kb(service: str) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=label, callback_data=f"sub:{code}")]
        for code, label in SUBTYPE_OPTIONS[service]
    ]
    rows.append([InlineKeyboardButton(text="← Назад", callback_data="back:service")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def branches_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=BRANCH_LABELS["1"], callback_data="br:1"),
         InlineKeyboardButton(text=BRANCH_LABELS["2_3"], callback_data="br:2_3")],
        [InlineKeyboardButton(text=BRANCH_LABELS["4_plus"], callback_data="br:4_plus")],
        [InlineKeyboardButton(text="← Назад", callback_data="back:subtype")],
    ])


def link_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Пропустити", callback_data="link:skip")],
        [InlineKeyboardButton(text="← Назад", callback_data="back:branches")],
    ])


def demo_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=DEMO_LABELS["yes"], callback_data="demo:yes")],
        [InlineKeyboardButton(text=DEMO_LABELS["no"], callback_data="demo:no")],
        [InlineKeyboardButton(text="← Назад", callback_data="back:link")],
    ])


def extra_choice_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Так, додати деталі (текст або голос)", callback_data="extra:yes")],
        [InlineKeyboardButton(text="Ні, надіслати заявку", callback_data="extra:no")],
        [InlineKeyboardButton(text="← Назад", callback_data="back:demo")],
    ])


def extra_wait_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="← Назад", callback_data="back:extra_choice")],
    ])


def admin_contact_kb(user_id: int, username: str | None) -> InlineKeyboardMarkup:
    url = f"https://t.me/{username}" if username else f"tg://user?id={user_id}"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Написати клієнту", url=url)],
    ])
