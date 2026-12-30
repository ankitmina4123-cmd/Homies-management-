# Homies Management Bot - premium part.
# Loaded automatically by main.py - do not run this file directly.
# ==================================================
#  PREMIUM: big heart on /start, auto reactions,
#  premium emojis + button icons/colours everywhere
# ==================================================

import inspect as _inspect

from telegram.ext import ExtBot

# Bots can put only ONE reaction on a message, so a random one is picked each time.
AUTO_REACTIONS = ["👍", "❤", "🔥", "🥰", "👏", "😁", "🎉", "🤩", "🙏", "👌",
                  "😍", "❤\u200d🔥", "💯", "⚡", "🏆", "🤝", "😎", "🆒", "💘", "🦄", "😘"]
_REACT_PAUSED_UNTIL = [0.0]   # set when Telegram says "too many requests"


async def _react(bot, chat_id, message_id, emoji, big=False):
    if time.monotonic() < _REACT_PAUSED_UNTIL[0]:
        return
    try:
        await bot.set_message_reaction(chat_id, message_id, reaction=emoji, is_big=big)
    except RetryAfter as exc:
        wait = exc.retry_after
        wait = wait.total_seconds() if hasattr(wait, "total_seconds") else float(wait)
        _REACT_PAUSED_UNTIL[0] = time.monotonic() + wait
    except TelegramError as exc:  # reactions disabled in the chat, message already deleted, ...
        log.debug("Reaction skipped: %s", exc)


async def start_reaction(update, context):
    """The big animated heart on the /start message."""
    msg = update.effective_message
    if msg:
        await _react(context.bot, msg.chat_id, msg.message_id, "❤", big=True)


def with_command_reaction(name, callback):
    """React only to a command this bot accepted (not to normal messages or rejected commands)."""
    @_functools.wraps(callback)
    async def runner(update, context):
        _FX_REJECTED.set(False)
        result = await callback(update, context)
        msg = update.effective_message
        chat = update.effective_chat
        if name == "start" or not msg or not chat or _FX_REJECTED.get():
            return result  # /start has its own big heart
        if get_setting(chat.id, "react", "1") == "1":
            await _react(context.bot, chat.id, msg.message_id, random.choice(AUTO_REACTIONS))
        return result

    return runner


async def react_command(update, context):
    await _toggle_setting_command(
        update, context, "react", "react",
        "✅ Auto reaction ON", "✅ Auto reaction OFF",
    )


# --------------------------------------------------
# Every outgoing message: premium emojis, button icons, colours, small caps
# --------------------------------------------------

_TITLE_BUTTONS = ("chatpick:", "oinfopick:", "oc:pick:")   # these show group names: keep as they are


def _premium_button(button):
    data = button.callback_data if isinstance(button.callback_data, str) else None
    if not (data or button.url):
        return button
    label = button.text
    extra = dict(button.api_kwargs or {})

    if "style" not in extra:
        low = label.lower()
        if any(k in low for k in ("✖", "❌", "cancel", "decline")):
            extra["style"] = "danger"
        elif any(k in low for k in ("✅", "accept", "confirm")):
            extra["style"] = "success"
        else:
            extra["style"] = "primary"

    _cemoji_map()
    regex = _CEMOJI_CACHE["regex"]
    found = regex.match(label) if regex is not None else None
    if found and label[found.end():].strip():
        extra["icon_custom_emoji_id"] = _CEMOJI_CACHE["map"][found.group(0).replace("\ufe0f", "")]
        label = label[found.end():].strip()

    if not (data or "").startswith(_TITLE_BUTTONS):
        label = _cap(label)

    return InlineKeyboardButton(label, url=button.url, callback_data=data, api_kwargs=extra)


def _premium_markup(markup):
    if not isinstance(markup, InlineKeyboardMarkup):
        return markup
    return InlineKeyboardMarkup([[_premium_button(b) for b in row] for row in markup.inline_keyboard])


def _premium_text(args, text_key, entity_key):
    text = args.get(text_key)
    if not isinstance(text, str) or not text or args.get(entity_key):
        return
    mode = args.get("parse_mode")
    mode = mode.upper() if isinstance(mode, str) else ""
    if mode not in ("", "HTML"):
        return
    source = text if mode == "HTML" else _html.escape(text, quote=False)
    fancy = custom_emoji_apply(source)
    if fancy != source:
        args[text_key] = fancy
        args["parse_mode"] = "HTML"


def _command_emoji_prefix(args, text_key, entity_key):
    """Apply the current command's emoji to outgoing text/captions, including menus."""
    selected = _CMD_EMOJI.get()
    text = args.get(text_key)
    if not selected or not isinstance(text, str) or not text or args.get(entity_key):
        return
    mode = args.get("parse_mode")
    if mode is not None and str(mode).upper() != "HTML":
        return
    emoji_id, fallback = selected
    if '<tg-emoji emoji-id="%s">' % emoji_id in text:
        return  # fx_reply already inserted it
    source = text if mode else _html.escape(text, quote=False)
    prefix = '<tg-emoji emoji-id="%s">%s</tg-emoji> ' % (emoji_id, _html.escape(fallback))
    if len(source) + len(prefix) > (1024 if text_key == "caption" else 4096):
        return
    args[text_key] = prefix + source
    args["parse_mode"] = "HTML"


def _premium_wrap(original):
    signature = _inspect.signature(original)

    async def wrapper(self, *args, **kwargs):
        try:
            bound = signature.bind(self, *args, **kwargs)
            values = bound.arguments
            if values.get("reply_markup") is not None:
                values["reply_markup"] = _premium_markup(values["reply_markup"])
            media = values.get("media")
            if isinstance(media, InputMediaPhoto) and media.caption:
                new = {"caption": media.caption, "parse_mode": media.parse_mode}
                _command_emoji_prefix(new, "caption", "caption_entities")
                _premium_text(new, "caption", "caption_entities")
                values["media"] = InputMediaPhoto(media.media, caption=new["caption"], parse_mode=new["parse_mode"])
            _command_emoji_prefix(values, "text", "entities")
            _command_emoji_prefix(values, "caption", "caption_entities")
            _premium_text(values, "text", "entities")
            _premium_text(values, "caption", "caption_entities")
        except Exception as exc:
            log.warning("Premium styling skipped: %s", exc)
            return await original(self, *args, **kwargs)
        try:
            return await original(*bound.args, **bound.kwargs)
        except BadRequest as exc:
            if "not modified" in str(exc).lower():
                raise
            log.warning("Premium message rejected (%s); sending the normal one.", exc)
            return await original(self, *args, **kwargs)

    return wrapper


for _name in ("send_message", "send_photo", "send_video", "send_animation", "send_document",
              "edit_message_text", "edit_message_caption", "edit_message_reply_markup",
              "edit_message_media"):
    setattr(ExtBot, _name, _premium_wrap(getattr(ExtBot, _name)))


# --------------------------------------------------
# Share the saved premium emojis with the music bot (Go process)
# --------------------------------------------------
_EMOJI_FILE = os.path.join(os.path.dirname(os.path.abspath(DB_FILE)), "premium_emoji.json")


def _cemoji_export():
    try:
        data = {"map": json.loads(jr_get_setting("emoji_map", "") or "{}"), "commands": {}}
        for name in _MUSIC_COMMANDS:
            raw = jr_get_setting("cmdemoji_" + name, "")
            if raw:
                data["commands"][name] = json.loads(raw)
        with open(_EMOJI_FILE + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        os.replace(_EMOJI_FILE + ".tmp", _EMOJI_FILE)
    except Exception as exc:
        log.warning("Premium emoji file not written: %s", exc)


_jr_set_setting_plain = jr_set_setting


def jr_set_setting(key, value):
    _jr_set_setting_plain(key, value)
    if key == "emoji_map" or key.startswith("cmdemoji_"):
        _cemoji_export()
