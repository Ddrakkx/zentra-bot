import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from config import Config
from db import LeadDB
from handlers import (
    IntakeForm,
    build_thank_you_text,
    cmd_start,
    on_branches_cb,
    on_demo_cb,
    on_extra_media,
    on_extra_no,
    on_extra_yes,
    on_link_text,
    on_niche_cb,
    on_service_cb,
    on_subtype_cb,
)


def make_user(uid=1001, username="client_sto", full_name="Андрій СТО"):
    return SimpleNamespace(id=uid, username=username, full_name=full_name)


def make_cfg(always_plural=False, db_path="test_leads.db"):
    return Config(
        bot_token="123:test",
        admin_chat_ids=(-100999888,),
        admin_thread_id=42,
        always_plural_reply=always_plural,
        db_path=db_path,
    )


def make_mock_bot():
    next_id = 100

    async def send_msg(**kwargs):
        nonlocal next_id
        next_id += 1
        return SimpleNamespace(message_id=next_id)

    return SimpleNamespace(
        send_message=AsyncMock(side_effect=send_msg),
        edit_message_text=AsyncMock(),
        delete_message=AsyncMock(),
    )


def run(coro):
    return asyncio.run(coro)


def test_thank_you_singular_vs_plural():
    cfg_split = make_cfg(always_plural=False)
    assert "напишу вам" in build_thank_you_text("direct", "1", cfg_split)
    assert "напишу вам" in build_thank_you_text("beauty", "1", cfg_split)
    assert "звʼяжемось" in build_thank_you_text("direct", "2_3", cfg_split)
    assert "звʼяжемось" in build_thank_you_text("direct", "4_plus", cfg_split)
    assert "звʼяжемось" in build_thank_you_text("pro", "1", cfg_split)
    assert "звʼяжемось" in build_thank_you_text("pro_beauty", "1", cfg_split)

    cfg_all = make_cfg(always_plural=True)
    assert "звʼяжемось" in build_thank_you_text("direct", "1", cfg_all)


def test_full_single_message_flow_with_voice_and_db(tmp_path: Path):
    async def scenario():
        storage = MemoryStorage()
        key = StorageKey(bot_id=1, chat_id=555, user_id=555)
        state = FSMContext(storage=storage, key=key)
        db = LeadDB(str(tmp_path / "leads.db"))
        cfg = make_cfg(always_plural=False, db_path=str(tmp_path / "leads.db"))
        user = make_user()
        bot = make_mock_bot()
        chat = SimpleNamespace(id=555)

        start_msg = SimpleNamespace(
            bot=bot,
            chat=chat,
            from_user=user,
            delete=AsyncMock(),
        )
        await cmd_start(start_msg, SimpleNamespace(args="pro_auto"), state)
        assert await state.get_state() == IntakeForm.niche
        # One prompt sent to client (id 101) and /start deleted
        assert bot.send_message.await_count == 1
        prompt_id = (await state.get_data())["prompt_msg_id"]
        assert prompt_id == 101
        start_msg.delete.assert_awaited_once()

        def mk_cb(data_str):
            msg = SimpleNamespace(
                bot=bot,
                chat=chat,
                message_id=prompt_id,
                edit_text=AsyncMock(),
            )
            return SimpleNamespace(data=data_str, from_user=user, message=msg, answer=AsyncMock())

        await on_niche_cb(mk_cb("niche:auto"), state)
        await on_service_cb(mk_cb("svc:site"), state)
        await on_subtype_cb(mk_cb("sub:biz"), state)
        await on_branches_cb(mk_cb("br:4_plus"), state)

        # Text input: user msg deleted, same prompt_msg_id edited via bot.edit_message_text
        link_msg = SimpleNamespace(
            bot=bot,
            chat=chat,
            text="https://instagram.com/papa_tire",
            from_user=user,
            delete=AsyncMock(),
        )
        await on_link_text(link_msg, state)
        link_msg.delete.assert_awaited_once()
        assert bot.edit_message_text.call_args.kwargs["message_id"] == prompt_id
        assert "безкоштовне демо" in bot.edit_message_text.call_args.kwargs["text"]

        await on_demo_cb(mk_cb("demo:yes"), state)
        await on_extra_yes(mk_cb("extra:yes"), state)
        assert await state.get_state() == IntakeForm.extra_input

        voice_msg = SimpleNamespace(
            bot=bot,
            chat=chat,
            from_user=user,
            voice=SimpleNamespace(file_id="v123"),
            audio=None,
            video_note=None,
            photo=None,
            document=None,
            caption=None,
            copy_to=AsyncMock(),
            delete=AsyncMock(),
        )
        await on_extra_media(voice_msg, state, cfg, db)

        # FSM cleared, voice copied BEFORE delete, same prompt edited into final thank-you
        assert await state.get_state() is None
        voice_msg.copy_to.assert_awaited_once_with(chat_id=-100999888, message_thread_id=42)
        voice_msg.delete.assert_awaited_once()
        # send_message called twice total: once for prompt #101 to user, once for lead card to admin
        assert bot.send_message.await_count == 2
        admin_kw = bot.send_message.call_args.kwargs
        assert admin_kw["chat_id"] == -100999888
        assert "Сайт → Повний сайт" in admin_kw["text"]
        assert "голосове повідомлення" in admin_kw["text"]
        final_edit_kw = bot.edit_message_text.call_args.kwargs
        assert final_edit_kw["chat_id"] == 555
        assert final_edit_kw["message_id"] == prompt_id
        assert "звʼяжемось" in final_edit_kw["text"]
        assert final_edit_kw["reply_markup"] is None

    run(scenario())


def test_solo_flow_no_extra(tmp_path: Path):
    async def scenario():
        storage = MemoryStorage()
        key = StorageKey(bot_id=1, chat_id=777, user_id=777)
        state = FSMContext(storage=storage, key=key)
        db = LeadDB(str(tmp_path / "leads.db"))
        cfg = make_cfg(always_plural=False, db_path=str(tmp_path / "leads.db"))
        user = make_user(uid=777, username=None, full_name="Марія <Salon>")
        bot = make_mock_bot()
        chat = SimpleNamespace(id=777)

        await cmd_start(SimpleNamespace(bot=bot, chat=chat, from_user=user, delete=AsyncMock()), SimpleNamespace(args=None), state)
        prompt_id = (await state.get_data())["prompt_msg_id"]

        def mk_cb(data_str):
            msg = SimpleNamespace(bot=bot, chat=chat, message_id=prompt_id, edit_text=AsyncMock())
            return SimpleNamespace(data=data_str, from_user=user, message=msg, answer=AsyncMock())

        await on_niche_cb(mk_cb("niche:beauty"), state)
        await on_service_cb(mk_cb("svc:bundle"), state)
        await on_subtype_cb(mk_cb("sub:basic"), state)
        await on_branches_cb(mk_cb("br:1"), state)
        await on_link_text(SimpleNamespace(bot=bot, chat=chat, text="@maria_nails", from_user=user, delete=AsyncMock()), state)
        await on_demo_cb(mk_cb("demo:no"), state)

        last_cb = mk_cb("extra:no")
        await on_extra_no(last_cb, state, cfg, db)

        admin_kw = bot.send_message.call_args.kwargs
        assert "&lt;Salon&gt;" in admin_kw["text"]
        assert "Сайт + бот разом → Базовий" in admin_kw["text"]
        assert admin_kw["reply_markup"].inline_keyboard[0][0].url == "tg://user?id=777"
        assert "напишу вам" in last_cb.message.edit_text.call_args.args[0]
        assert last_cb.message.edit_text.call_args.kwargs["reply_markup"] is None

    run(scenario())
