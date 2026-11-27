from html import escape
import logging
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.filters.command import CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from config import Config
from db import LeadDB
from keyboards import (
    BRANCH_LABELS,
    DEMO_LABELS,
    NICHE_LABELS,
    SERVICE_LABELS,
    admin_contact_kb,
    branches_kb,
    demo_kb,
    extra_choice_kb,
    extra_wait_kb,
    get_subtype_label,
    link_kb,
    niche_custom_kb,
    niche_kb,
    service_kb,
    subtype_kb,
)

log = logging.getLogger(__name__)
router = Router()


class IntakeForm(StatesGroup):
    niche = State()
    niche_custom = State()
    service = State()
    subtype = State()
    branches = State()
    business_link = State()
    demo_24h = State()
    extra_choice = State()
    extra_input = State()


def is_plural_reply(source: str, branches_code: str, cfg: Config) -> bool:
    if cfg.always_plural_reply:
        return True
    src = source.lower()
    if "pro" in src or branches_code in ("2_3", "4_plus"):
        return True
    return False


def build_thank_you_text(source: str, branches_code: str, cfg: Config) -> str:
    if is_plural_reply(source, branches_code, cfg):
        return (
            "Дякуємо! Вашу заявку прийнято.\n\n"
            "Скоро з вами звʼяжемось у Telegram."
        )
    return (
        "Дякуємо! Вашу заявку прийнято.\n\n"
        "Скоро напишу вам у Telegram."
    )


def format_admin_card(lead_id: int, user, data: dict) -> str:
    username_str = f"@{escape(user.username)}" if user.username else "без username"
    full_name = escape(user.full_name or "Клієнт")
    source = escape(data.get("source") or "direct")
    niche = escape(data.get("niche_label", "—"))
    service = escape(data.get("service_label", "—"))
    subtype = escape(data.get("subtype_label", "—"))
    branches = escape(data.get("branches_label", "—"))
    link = escape(data.get("business_link") or "не вказано")
    demo = escape(data.get("demo_label", "—"))
    extra = escape(data.get("extra_text") or "немає")
    media_note = escape(data.get("media_kind") or "")

    lines = [
        f"<b>Нова заявка #{lead_id}</b> <code>[{source}]</code>",
        "",
        f"<b>Клієнт:</b> {full_name} ({username_str}, ID <code>{user.id}</code>)",
        f"<b>Ніша:</b> {niche}",
        f"<b>Потрібно:</b> {service} → {subtype}",
        f"<b>Точок:</b> {branches}",
        f"<b>Бізнес / лінк:</b> {link}",
        f"<b>Демо за 24 год:</b> {demo}",
        f"<b>Додатково:</b> {extra}",
    ]
    if media_note:
        lines.append(f"<b>Вкладення:</b> {media_note} (надіслано нижче)")
    return "\n".join(lines)


async def safe_delete_message(msg: Message | None) -> None:
    if msg is None:
        return
    try:
        await msg.delete()
    except Exception:
        pass


async def safe_delete_by_id(bot, chat_id: int, message_id: int | None) -> None:
    if not message_id:
        return
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except Exception:
        pass


async def render_panel(
    *,
    bot,
    chat_id: int,
    state: FSMContext,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    cb_msg: Message | None = None,
    keep_state: bool = True,
) -> int:
    """Поддерживает одно активное сообщение в чате: редактирует существующее или создаёт новое."""
    if cb_msg is not None:
        try:
            await cb_msg.edit_text(text, reply_markup=reply_markup, parse_mode="HTML")
            if keep_state:
                await state.update_data(prompt_msg_id=cb_msg.message_id)
            return cb_msg.message_id
        except TelegramBadRequest as exc:
            if "message is not modified" in str(exc).lower():
                return cb_msg.message_id
        except Exception:
            pass

    data = await state.get_data()
    prompt_msg_id = data.get("prompt_msg_id")
    if prompt_msg_id:
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=prompt_msg_id,
                text=text,
                reply_markup=reply_markup,
                parse_mode="HTML",
            )
            return int(prompt_msg_id)
        except TelegramBadRequest as exc:
            if "message is not modified" in str(exc).lower():
                return int(prompt_msg_id)
        except Exception:
            pass

    sent = await bot.send_message(
        chat_id=chat_id,
        text=text,
        reply_markup=reply_markup,
        parse_mode="HTML",
    )
    if keep_state:
        await state.update_data(prompt_msg_id=sent.message_id)
    return sent.message_id


async def finalize_lead(
    *,
    bot,
    chat_id: int,
    user,
    state: FSMContext,
    cfg: Config,
    db: LeadDB,
    extra_text: str = "",
    media_msg: Message | None = None,
    media_kind: str = "",
    cb_msg: Message | None = None,
    user_msg_to_delete: Message | None = None,
) -> None:
    data = await state.get_data()
    data["extra_text"] = extra_text
    data["media_kind"] = media_kind

    lead_id = db.save_lead(
        user_id=user.id,
        username=user.username,
        full_name=user.full_name or "",
        source=data.get("source", "direct"),
        niche=data.get("niche_label", ""),
        service=data.get("service_label", ""),
        subtype=data.get("subtype_label", ""),
        branches=data.get("branches_label", ""),
        business_link=data.get("business_link", ""),
        demo_24h=data.get("demo_label", ""),
        extra_text=extra_text,
        media_kind=media_kind,
    )

    card_text = format_admin_card(lead_id, user, data)
    kb = admin_contact_kb(user.id, user.username)

    if not cfg.admin_chat_ids:
        log.warning("ADMIN_CHAT_IDS пуст — заявка #%s сохранена в БД, но не отправлена в чат", lead_id)

    for admin_id in cfg.admin_chat_ids:
        try:
            await bot.send_message(
                chat_id=admin_id,
                text=card_text,
                parse_mode="HTML",
                reply_markup=kb,
                message_thread_id=cfg.admin_thread_id,
            )
            if media_msg is not None:
                await media_msg.copy_to(
                    chat_id=admin_id,
                    message_thread_id=cfg.admin_thread_id,
                )
        except Exception as exc:
            log.exception("Failed to deliver lead #%s to chat %s: %s", lead_id, admin_id, exc)

    # Удаляем введённое сообщение клиента только после copy_to админу
    await safe_delete_message(user_msg_to_delete)

    thank_you = build_thank_you_text(data.get("source", "direct"), data.get("branches_code", "1"), cfg)
    await render_panel(
        bot=bot,
        chat_id=chat_id,
        state=state,
        text=thank_you,
        reply_markup=None,
        cb_msg=cb_msg,
        keep_state=False,
    )
    await state.clear()


# --- Step screens ---

async def ask_niche(bot, chat_id: int, state: FSMContext, cb_msg: Message | None = None) -> None:
    await state.set_state(IntakeForm.niche)
    text = (
        "Привіт! Щоб підказати точну ціну та формат, дайте відповідь на 5 коротких питань.\n\n"
        "<b>1. Яка у вас сфера бізнесу?</b>"
    )
    await render_panel(bot=bot, chat_id=chat_id, state=state, text=text, reply_markup=niche_kb(), cb_msg=cb_msg)


async def ask_niche_custom(bot, chat_id: int, state: FSMContext, cb_msg: Message | None = None, hint: str = "") -> None:
    await state.set_state(IntakeForm.niche_custom)
    text = "<b>1. Напишіть, будь ласка, яка у вас сфера бізнесу:</b>"
    if hint:
        text += f"\n\n<i>{hint}</i>"
    await render_panel(bot=bot, chat_id=chat_id, state=state, text=text, reply_markup=niche_custom_kb(), cb_msg=cb_msg)


async def ask_service(bot, chat_id: int, state: FSMContext, cb_msg: Message | None = None) -> None:
    await state.set_state(IntakeForm.service)
    await render_panel(
        bot=bot,
        chat_id=chat_id,
        state=state,
        text="<b>2. Що саме вам потрібно?</b>",
        reply_markup=service_kb(),
        cb_msg=cb_msg,
    )


async def ask_subtype(bot, chat_id: int, state: FSMContext, service: str, cb_msg: Message | None = None) -> None:
    await state.set_state(IntakeForm.subtype)
    prompts = {
        "site": "<b>Який саме сайт вам потрібен?</b>",
        "bot": "<b>Який формат бота потрібен?</b>",
        "bundle": "<b>Який комплект розглядаєте?</b>",
    }
    await render_panel(
        bot=bot,
        chat_id=chat_id,
        state=state,
        text=prompts[service],
        reply_markup=subtype_kb(service),
        cb_msg=cb_msg,
    )


async def ask_branches(bot, chat_id: int, state: FSMContext, cb_msg: Message | None = None) -> None:
    await state.set_state(IntakeForm.branches)
    await render_panel(
        bot=bot,
        chat_id=chat_id,
        state=state,
        text="<b>3. Скільки у вас точок / філій?</b>",
        reply_markup=branches_kb(),
        cb_msg=cb_msg,
    )


async def ask_link(bot, chat_id: int, state: FSMContext, cb_msg: Message | None = None, hint: str = "") -> None:
    await state.set_state(IntakeForm.business_link)
    text = (
        "<b>4. Назва бізнесу або посилання на Instagram / сайт</b>\n"
        "Напишіть одним повідомленням (або натисніть «Пропустити»):"
    )
    if hint:
        text += f"\n\n<i>{hint}</i>"
    await render_panel(bot=bot, chat_id=chat_id, state=state, text=text, reply_markup=link_kb(), cb_msg=cb_msg)


async def ask_demo(bot, chat_id: int, state: FSMContext, cb_msg: Message | None = None) -> None:
    await state.set_state(IntakeForm.demo_24h)
    await render_panel(
        bot=bot,
        chat_id=chat_id,
        state=state,
        text="<b>5. Чи хочете побачити безкоштовне демо (прототип) саме під ваш бізнес за 24 години?</b>",
        reply_markup=demo_kb(),
        cb_msg=cb_msg,
    )


async def ask_extra_choice(bot, chat_id: int, state: FSMContext, cb_msg: Message | None = None) -> None:
    await state.set_state(IntakeForm.extra_choice)
    await render_panel(
        bot=bot,
        chat_id=chat_id,
        state=state,
        text="<b>6. Чи хочете додати додаткову інформацію або своє питання?</b>",
        reply_markup=extra_choice_kb(),
        cb_msg=cb_msg,
    )


async def ask_extra_input(bot, chat_id: int, state: FSMContext, cb_msg: Message | None = None, hint: str = "") -> None:
    await state.set_state(IntakeForm.extra_input)
    text = (
        "Напишіть текстом або надішліть <b>голосове повідомлення</b> (також можна прикріпити фото чи файл).\n\n"
        "Щойно надішлете — заявка одразу піде в роботу."
    )
    if hint:
        text += f"\n\n<i>{hint}</i>"
    await render_panel(bot=bot, chat_id=chat_id, state=state, text=text, reply_markup=extra_wait_kb(), cb_msg=cb_msg)


# --- Commands ---

@router.message(Command("id"))
async def cmd_id(message: Message) -> None:
    tid = message.message_thread_id
    lines = [f"Chat ID: <code>{message.chat.id}</code>", f"Type: <code>{message.chat.type}</code>"]
    if tid is not None:
        lines.append(f"Thread ID: <code>{tid}</code>")
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject, state: FSMContext) -> None:
    old_data = await state.get_data()
    old_prompt_id = old_data.get("prompt_msg_id")
    await state.clear()
    await safe_delete_by_id(message.bot, message.chat.id, old_prompt_id)
    await safe_delete_message(message)

    source = (command.args or "direct").strip()[:64] or "direct"
    await state.update_data(source=source)
    await ask_niche(message.bot, message.chat.id, state)


# --- Step 1: Niche ---

@router.callback_query(IntakeForm.niche, F.data.startswith("niche:"))
async def on_niche_cb(cb: CallbackQuery, state: FSMContext) -> None:
    code = cb.data.split(":", 1)[1]
    if code == "other":
        await ask_niche_custom(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
        await cb.answer()
        return
    await state.update_data(niche_code=code, niche_label=NICHE_LABELS[code])
    await ask_service(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    await cb.answer()


@router.message(IntakeForm.niche_custom, F.text)
async def on_niche_custom(message: Message, state: FSMContext) -> None:
    val = message.text.strip()[:120]
    await safe_delete_message(message)
    if not val:
        await ask_niche_custom(message.bot, message.chat.id, state, hint="Напишіть кількома словами вашу сферу бізнесу.")
        return
    await state.update_data(niche_code="other", niche_label=val)
    await ask_service(message.bot, message.chat.id, state)


@router.message(IntakeForm.niche_custom)
async def on_niche_custom_invalid(message: Message, state: FSMContext) -> None:
    await safe_delete_message(message)
    await ask_niche_custom(message.bot, message.chat.id, state, hint="Надішліть, будь ласка, текстом.")


# --- Step 2: Service & Subtype ---

@router.callback_query(IntakeForm.service, F.data.startswith("svc:"))
async def on_service_cb(cb: CallbackQuery, state: FSMContext) -> None:
    code = cb.data.split(":", 1)[1]
    await state.update_data(service_code=code, service_label=SERVICE_LABELS[code])
    await ask_subtype(cb.message.bot, cb.message.chat.id, state, code, cb_msg=cb.message)
    await cb.answer()


@router.callback_query(IntakeForm.subtype, F.data.startswith("sub:"))
async def on_subtype_cb(cb: CallbackQuery, state: FSMContext) -> None:
    code = cb.data.split(":", 1)[1]
    data = await state.get_data()
    svc = data.get("service_code", "site")
    await state.update_data(subtype_code=code, subtype_label=get_subtype_label(svc, code))
    await ask_branches(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    await cb.answer()


# --- Step 3: Branches ---

@router.callback_query(IntakeForm.branches, F.data.startswith("br:"))
async def on_branches_cb(cb: CallbackQuery, state: FSMContext) -> None:
    code = cb.data.split(":", 1)[1]
    await state.update_data(branches_code=code, branches_label=BRANCH_LABELS[code])
    await ask_link(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    await cb.answer()


# --- Step 4: Name / Link ---

@router.callback_query(IntakeForm.business_link, F.data == "link:skip")
async def on_link_skip(cb: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(business_link="")
    await ask_demo(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    await cb.answer()


@router.message(IntakeForm.business_link, F.text)
async def on_link_text(message: Message, state: FSMContext) -> None:
    val = message.text.strip()[:300]
    await safe_delete_message(message)
    await state.update_data(business_link=val)
    await ask_demo(message.bot, message.chat.id, state)


@router.message(IntakeForm.business_link)
async def on_link_invalid(message: Message, state: FSMContext) -> None:
    await safe_delete_message(message)
    await ask_link(
        message.bot,
        message.chat.id,
        state,
        hint="Надішліть назву або посилання текстом, або натисніть «Пропустити».",
    )


# --- Step 5: 24h Demo ---

@router.callback_query(IntakeForm.demo_24h, F.data.startswith("demo:"))
async def on_demo_cb(cb: CallbackQuery, state: FSMContext) -> None:
    code = cb.data.split(":", 1)[1]
    await state.update_data(demo_code=code, demo_label=DEMO_LABELS[code])
    await ask_extra_choice(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    await cb.answer()


# --- Step 6: Extra info (text / voice / media) ---

@router.callback_query(IntakeForm.extra_choice, F.data == "extra:no")
async def on_extra_no(cb: CallbackQuery, state: FSMContext, cfg: Config, db: LeadDB) -> None:
    await finalize_lead(
        bot=cb.message.bot,
        chat_id=cb.message.chat.id,
        user=cb.from_user,
        state=state,
        cfg=cfg,
        db=db,
        extra_text="без додаткових деталей",
        cb_msg=cb.message,
    )
    await cb.answer()


@router.callback_query(IntakeForm.extra_choice, F.data == "extra:yes")
async def on_extra_yes(cb: CallbackQuery, state: FSMContext) -> None:
    await ask_extra_input(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    await cb.answer()


@router.message(IntakeForm.extra_input, F.text)
async def on_extra_text(message: Message, state: FSMContext, cfg: Config, db: LeadDB) -> None:
    text = message.text.strip()[:2000]
    await finalize_lead(
        bot=message.bot,
        chat_id=message.chat.id,
        user=message.from_user,
        state=state,
        cfg=cfg,
        db=db,
        extra_text=text,
        user_msg_to_delete=message,
    )


@router.message(IntakeForm.extra_input, F.voice | F.audio | F.video_note | F.photo | F.document)
async def on_extra_media(message: Message, state: FSMContext, cfg: Config, db: LeadDB) -> None:
    if message.voice:
        kind = "голосове повідомлення"
    elif message.video_note:
        kind = "відеоповідомлення"
    elif message.audio:
        kind = "аудіофайл"
    elif message.photo:
        kind = "фото"
    else:
        kind = "документ"
    caption = (message.caption or "").strip()[:1500]
    await finalize_lead(
        bot=message.bot,
        chat_id=message.chat.id,
        user=message.from_user,
        state=state,
        cfg=cfg,
        db=db,
        extra_text=caption or f"({kind})",
        media_msg=message,
        media_kind=kind,
        user_msg_to_delete=message,
    )


@router.message(IntakeForm.extra_input)
async def on_extra_unsupported(message: Message, state: FSMContext) -> None:
    await safe_delete_message(message)
    await ask_extra_input(
        message.bot,
        message.chat.id,
        state,
        hint="Надішліть, будь ласка, текст, голосове повідомлення, фото або файл.",
    )


# --- Back navigation ---

@router.callback_query(F.data.startswith("back:"))
async def on_back(cb: CallbackQuery, state: FSMContext) -> None:
    target = cb.data.split(":", 1)[1]
    data = await state.get_data()
    if target == "niche":
        await ask_niche(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    elif target == "service":
        await ask_service(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    elif target == "subtype":
        await ask_subtype(cb.message.bot, cb.message.chat.id, state, data.get("service_code", "site"), cb_msg=cb.message)
    elif target == "branches":
        await ask_branches(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    elif target == "link":
        await ask_link(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    elif target == "demo":
        await ask_demo(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    elif target == "extra_choice":
        await ask_extra_choice(cb.message.bot, cb.message.chat.id, state, cb_msg=cb.message)
    await cb.answer()
