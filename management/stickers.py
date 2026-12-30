# Homies Management Bot - stickers part.
# Loaded automatically by main.py - do not run this file directly.

# ==================================================
#  COMMAND STICKERS  (/setpack)
#  The owner gives a sticker pack link. After a command succeeds the bot sends
#  one sticker from that pack: an angry one for ban/kick/mute/warn, a happy one
#  for pin/unban/unmute/approve. The mood is chosen from each sticker's emoji.
# ==================================================

import os
import asyncio
import functools as _functools

STICKER_ANGRY = set("😡😠🤬👿😤💢😾👊😈💀☠👹")
STICKER_HAPPY = set("😊😀😃😄😁😆🥳🎉😍🥰😘😎🤩😇😉☺👍👏🙌❤💖💕✨🤗😋🥹😺😸💃🕺")
STICKER_MOODS = {
    "ban": "angry", "sban": "angry", "tban": "angry", "kick": "angry", "mute": "angry",
    "tmute": "angry", "warn": "angry", "joinban": "angry",
    "pin": "happy", "pinloud": "happy", "unban": "happy", "unmute": "happy",
    "approve": "happy", "joinunban": "happy",
}
STICKER_REFRESH_SECONDS = 6 * 3600
STICKER_RETRY_SECONDS = 600
_STICKER_CACHE = {"name": "", "moods": {"angry": [], "happy": []}, "at": 0.0}


def _sticker_pack_name():
    try:
        return (jr_get_setting("sticker_pack", "") or "").strip()
    except Exception:
        return ""


def _sticker_moods_from_set(sticker_set):
    moods = {"angry": [], "happy": []}
    for sticker in getattr(sticker_set, "stickers", None) or []:
        emoji = set((getattr(sticker, "emoji", "") or "").replace("️", ""))
        file_id = getattr(sticker, "file_id", None)
        if not file_id:
            continue
        if emoji & STICKER_ANGRY:
            moods["angry"].append(file_id)
        if emoji & STICKER_HAPPY:
            moods["happy"].append(file_id)
    return moods


def parse_sticker_pack_name(text):
    text = (text or "").strip()
    found = re.search(r"(?:addstickers/|[?&]set=)([A-Za-z0-9_]+)", text)
    if found:
        return found.group(1)
    if re.fullmatch(r"[A-Za-z0-9_]{1,64}", text):
        return text
    return ""


async def _sticker_load(bot, name):
    sticker_set = await bot.get_sticker_set(name)
    if str(getattr(sticker_set, "sticker_type", "regular") or "regular") == "custom_emoji":
        raise ValueError("custom emoji pack")
    moods = _sticker_moods_from_set(sticker_set)
    _STICKER_CACHE.update(name=name, moods=moods, at=time.monotonic())
    return moods, len(getattr(sticker_set, "stickers", None) or [])


async def sticker_pick(bot, mood):
    name = _sticker_pack_name()
    if not name:
        return None
    cache = _STICKER_CACHE
    now = time.monotonic()
    age = now - cache["at"]
    has_any = bool(cache["moods"]["angry"] or cache["moods"]["happy"])
    if cache["name"] != name:
        need = True
    elif not has_any:
        need = age > STICKER_RETRY_SECONDS
    else:
        need = age > STICKER_REFRESH_SECONDS
    if need:
        try:
            await _sticker_load(bot, name)
        except Exception as exc:
            log.warning("Sticker pack %r could not be loaded: %s", name, exc)
            same = cache["name"] == name
            cache["name"] = name
            if not same:
                cache["moods"] = {"angry": [], "happy": []}
            keep = bool(cache["moods"]["angry"] or cache["moods"]["happy"])
            # try again in 10 minutes
            cache["at"] = now - (STICKER_REFRESH_SECONDS - STICKER_RETRY_SECONDS) if keep else now
    choices = cache["moods"].get(mood) or []
    return random.choice(choices) if choices else None


async def send_mood_sticker(update, context, mood):
    msg = update.effective_message
    chat = update.effective_chat
    if not msg or not chat:
        return
    file_id = await sticker_pick(context.bot, mood)
    if not file_id:
        return
    try:
        await msg.reply_sticker(sticker=file_id)
    except TelegramError:
        try:
            await context.bot.send_sticker(chat.id, file_id)
        except TelegramError as exc:
            log.warning("Command sticker could not be sent: %s", exc)


def with_command_sticker(name, callback):
    """Send a mood sticker after the command finished with a success message."""
    mood = STICKER_MOODS.get(name)
    if not mood:
        return callback

    @_functools.wraps(callback)
    async def runner(update, context):
        _FX_LAST_KEY.set(None)
        await callback(update, context)
        try:
            if _FX_LAST_KEY.get() in (None, "", "❌"):
                return
            await send_mood_sticker(update, context, mood)
        except Exception as exc:  # a sticker must never break a command
            log.warning("Command sticker skipped: %s", exc)

    return runner


async def setpack_command(update, context):
    msg = update.effective_message
    user = update.effective_user
    if not msg or not user:
        return
    if not jr_is_bot_manager(user.id):
        await fx_reply(msg, "❌ Only the bot owner or managers can use this command.")
        return

    typed = (context.args[0].strip() if context.args else "")
    replied = getattr(msg, "reply_to_message", None)
    replied_sticker = getattr(replied, "sticker", None) if replied else None

    if typed.lower() in ("off", "remove", "clear", "stop", "delete"):
        jr_set_setting("sticker_pack", "")
        _STICKER_CACHE.update(name="", moods={"angry": [], "happy": []}, at=0.0)
        await fx_reply(msg, "✅ Command stickers turned off.")
        return

    name = parse_sticker_pack_name(typed) if typed else ""
    if not name and replied_sticker is not None:
        name = getattr(replied_sticker, "set_name", "") or ""

    if not name:
        current = _sticker_pack_name()
        lines = ["Usage: /setpack https://t.me/addstickers/PackName"]
        lines.append("You can also reply to any sticker of the pack with /setpack.")
        lines.append("/setpack off - turn command stickers off.")
        lines.append("Current pack: " + ("<code>%s</code>" % current if current else "not set"))
        await fx_reply(msg, "\n".join(lines), parse_mode="HTML")
        return

    try:
        moods, total = await _sticker_load(context.bot, name)
    except ValueError:
        await fx_reply(msg, "❌ That is a custom emoji pack. Send a normal sticker pack.")
        return
    except TelegramError:
        await fx_reply(msg, "❌ Sticker pack not found. Send the link like https://t.me/addstickers/PackName")
        return

    jr_set_setting("sticker_pack", name)
    lines = [
        "✅ Sticker pack saved",
        "Pack: <code>%s</code>" % name,
        "Stickers in pack: %d" % total,
        "Angry stickers (ban, kick, mute, warn): %d" % len(moods["angry"]),
        "Happy stickers (pin, unban, unmute, approve): %d" % len(moods["happy"]),
    ]
    if not moods["angry"] or not moods["happy"]:
        lines.append("Some stickers in this pack have no matching emoji, so that mood sends no sticker.")
    await fx_reply(msg, "\n".join(lines), parse_mode="HTML")
    for mood in ("angry", "happy"):
        if moods[mood]:
            try:
                await msg.reply_sticker(sticker=random.choice(moods[mood]))
            except TelegramError as exc:
                log.warning("Sticker preview failed: %s", exc)


# ==================================================
#  PREMIUM (CUSTOM) EMOJIS  (/setemoji)
#  The owner gives a premium emoji pack link (https://t.me/addemoji/PackName).
#  The bot reads which normal emoji each premium emoji stands for and then
#  shows the premium version in its command replies (fx_reply).
#  Telegram only shows them if the account that created the bot in BotFather
#  has Telegram Premium (or the bot owns Fragment usernames). If Telegram
#  refuses the message, the bot simply sends the same reply with normal emojis.
# ==================================================

_CEMOJI_CACHE = {"loaded": False, "map": {}, "regex": None}


def _cemoji_set(mapping):
    """Keep the emoji map in memory and prepare the matching regex."""
    clean = {}
    for key, value in (mapping or {}).items():
        key = str(key).replace("\ufe0f", "")
        if key and value and not key.isascii():
            clean[key] = str(value)
    regex = None
    if clean:
        keys = sorted(clean, key=len, reverse=True)
        regex = re.compile("(?:%s)\ufe0f?" % "|".join(re.escape(k) for k in keys))
    _CEMOJI_CACHE.update(map=clean, regex=regex, loaded=True)


def _cemoji_map():
    if not _CEMOJI_CACHE["loaded"]:
        data = {}
        try:
            raw = jr_get_setting("emoji_map", "") or ""
            parsed = json.loads(raw) if raw else {}
            if isinstance(parsed, dict):
                data = parsed
        except Exception as exc:
            log.warning("Premium emoji map could not be read: %s", exc)
        _cemoji_set(data)
    return _CEMOJI_CACHE["map"]


def _cemoji_sub(match):
    emoji = match.group(0)
    emoji_id = _CEMOJI_CACHE["map"].get(emoji.replace("\ufe0f", ""))
    if not emoji_id:
        return emoji
    return '<tg-emoji emoji-id="%s">%s</tg-emoji>' % (emoji_id, emoji)


def custom_emoji_apply(html_text):
    """Swap normal emojis in an HTML message for the saved premium emojis."""
    if not _cemoji_map() or _CEMOJI_CACHE["regex"] is None:
        return html_text
    regex = _CEMOJI_CACHE["regex"]
    out = []
    skip = 0
    for i, seg in enumerate(re.split(r"(<[^>]*>)", html_text)):
        if i % 2:
            low = seg.lower()
            if re.match(r"<(code|pre|a|tg-emoji)[\s>]", low):
                skip += 1
            elif re.match(r"</(code|pre|a|tg-emoji)>", low):
                skip = max(0, skip - 1)
            out.append(seg)
        elif skip:
            out.append(seg)
        else:
            out.append(regex.sub(_cemoji_sub, seg))
    return "".join(out)


def parse_emoji_pack_name(text):
    text = (text or "").strip()
    found = re.search(r"(?:addemoji/|addstickers/|[?&]set=)([A-Za-z0-9_]+)", text)
    if found:
        return found.group(1)
    if re.fullmatch(r"[A-Za-z0-9_]{1,64}", text):
        return text
    return ""


async def _cemoji_load(bot, name):
    sticker_set = await bot.get_sticker_set(name)
    mapping = {}
    total = 0
    for sticker in getattr(sticker_set, "stickers", None) or []:
        total += 1
        emoji_id = getattr(sticker, "custom_emoji_id", None)
        emoji = (getattr(sticker, "emoji", "") or "").replace("\ufe0f", "")
        if emoji_id and emoji and not emoji.isascii() and emoji not in mapping:
            mapping[emoji] = str(emoji_id)
    if not mapping:
        raise ValueError("no premium emojis in this pack")
    return mapping, total


def _custom_emoji_ids_from(message):
    ids = []
    if not message:
        return ids
    entities = list(getattr(message, "entities", None) or []) + list(getattr(message, "caption_entities", None) or [])
    for entity in entities:
        emoji_id = getattr(entity, "custom_emoji_id", None)
        if emoji_id and str(getattr(entity, "type", "")).endswith("custom_emoji"):
            ids.append(str(emoji_id))
    return ids


async def setemoji_command(update, context):
    msg = update.effective_message
    user = update.effective_user
    if not msg or not user:
        return
    if not jr_is_bot_manager(user.id):
        await fx_reply(msg, "❌ Only the bot owner or managers can use this command.")
        return

    typed = (context.args[0].strip() if context.args else "")
    replied = getattr(msg, "reply_to_message", None)

    if typed.lower() in ("off", "remove", "clear", "stop", "delete"):
        jr_set_setting("emoji_pack", "")
        jr_set_setting("emoji_map", "")
        _cemoji_set({})
        await fx_reply(msg, "✅ Premium emojis turned off.")
        return

    adding = typed.lower() == "add"
    if adding:
        typed = context.args[1].strip() if len(context.args) > 1 else ""

    name = parse_emoji_pack_name(typed) if typed else ""
    if not name:
        ids = _custom_emoji_ids_from(msg) + _custom_emoji_ids_from(replied)
        if ids:
            try:
                found = await context.bot.get_custom_emoji_stickers(ids[:1])
                name = (getattr(found[0], "set_name", "") or "") if found else ""
            except TelegramError as exc:
                log.warning("Premium emoji lookup failed: %s", exc)

    if not name:
        current = jr_get_setting("emoji_pack", "")
        lines = ["Usage: /setemoji https://t.me/addemoji/PackName"]
        lines.append("You can also send or reply with any premium emoji of the pack and /setemoji.")
        lines.append("/setemoji off - turn premium emojis off.")
        lines.append("Current pack: " + ("<code>%s</code>" % current if current else "not set"))
        await fx_reply(msg, "\n".join(lines), parse_mode="HTML")
        return

    try:
        mapping, total = await _cemoji_load(context.bot, name)
    except ValueError:
        await fx_reply(msg, "❌ That pack has no premium emojis. Send a premium emoji pack link like https://t.me/addemoji/PackName")
        return
    except TelegramError:
        await fx_reply(msg, "❌ Emoji pack not found. Send the link like https://t.me/addemoji/PackName")
        return

    pack_label = name
    if adding:
        mapping = {**mapping, **_cemoji_map()}   # emojis from earlier packs stay
        old = jr_get_setting("emoji_pack", "")
        pack_label = old + ", " + name if old else name
    jr_set_setting("emoji_pack", pack_label)
    jr_set_setting("emoji_map", json.dumps(mapping, ensure_ascii=False))
    _cemoji_set(mapping)
    lines = [
        "✅ Premium emoji pack saved",
        "Pack: <code>%s</code>" % name,
        "Premium emojis in pack: %d" % total,
        "Different emojis it can replace: %d" % len(mapping),
        "Preview: " + " ".join(list(mapping)[:8]),
        "Emojis that are not in this pack stay normal. If your bot creator account has no Telegram Premium, normal emojis are shown.",
    ]
    await fx_reply(msg, "\n".join(lines), parse_mode="HTML")


_MUSIC_COMMANDS = frozenset((
    "play", "p", "fplay", "fp", "vplay", "v", "fvplay", "fvp", "pause", "resume", "skip", "end",
    "mstop", "seek", "loop", "queue", "remove", "mix", "vmute", "vunmute", "autoplay", "join",
    "link", "reload", "auth", "addauth", "removeauth", "rmauth", "authlist", "msettings", "vclog",
    "ping", "mstats", "privacy", "cplist", "createplaylist", "deleteplaylist", "addtoplist",
    "addtoplaylist", "rmplist", "removefromplaylist", "plistinfo", "playlistinfo", "myplist",
    "myplaylists",
))


# Per-command premium emoji: reply to a premium emoji with /e ban (or /eban).
async def setcmdemoji_command(update, context):
    msg, user = update.effective_message, update.effective_user
    if not msg or not user:
        return
    if not jr_is_bot_manager(user.id):
        await fx_reply(msg, "❌ Only the bot owner or managers can use this command.")
        return
    # Read the raw text, so /e ban, /eban, /e"ban" and /e /ban all work.
    parts = (msg.text or msg.caption or "").split()
    if not parts:
        return
    head, rest = parts[0][1:], parts[1:]
    quote_marks = '"\'“”‘’'
    cut = min([head.find(q) for q in quote_marks if q in head] or [len(head)])
    head, glued = head[:cut], head[cut:]
    command = head.split("@")[0].lower()
    if glued:
        rest.insert(0, glued)
    if command.startswith("e") and command[1:] in (_KNOWN_COMMANDS | _MUSIC_COMMANDS):   # /eban
        rest.insert(0, command[1:])
    name = rest[0].strip(quote_marks).lstrip("/").split("@")[0].lower() if rest else ""
    if not name:
        await fx_reply(msg, "Usage: reply to a premium emoji with /e ban (or /eban). Use /e ban off to remove it.")
        return
    if name not in (_KNOWN_COMMANDS | _MUSIC_COMMANDS):
        await fx_reply(msg, "❌ Unknown command.")
        return
    key = "cmdemoji_" + name
    if len(rest) > 1 and rest[1].lower() == "off":
        jr_set_setting(key, "")
        await fx_reply(msg, "✅ Command emoji removed from /" + name)
        return
    ids = _custom_emoji_ids_from(msg.reply_to_message) or _custom_emoji_ids_from(msg)
    if not ids:
        await fx_reply(msg, "❌ Reply to a message containing a premium emoji.")
        return
    try:
        stickers = await context.bot.get_custom_emoji_stickers(ids[:1])
        if not stickers:
            await fx_reply(msg, "❌ Emoji not found.")
            return
        emoji = stickers[0].emoji or "✨"
        jr_set_setting(key, json.dumps([ids[0], emoji], ensure_ascii=False))
        await fx_reply(msg, "✅ Emoji saved for /" + name)
    except TelegramError as exc:
        log.warning("Command emoji lookup failed: %s", exc)
        await fx_reply(msg, "❌ Could not read that emoji.")


def _cmd_emoji_delete_seconds():
    """CMD_EMOJI_DELETE_SECONDS from the environment; 0 or empty keeps the emoji."""
    try:
        return max(0, int(os.getenv("CMD_EMOJI_DELETE_SECONDS", "0").strip() or 0))
    except ValueError:
        return 0


async def _delete_later(message, seconds):
    await asyncio.sleep(seconds)
    try:
        await message.delete()
    except TelegramError as exc:
        log.warning("Command emoji not deleted: %s", exc)


async def _send_command_emoji(update, context, name):
    """Send the emoji saved for this command as its own message."""
    chat, msg = update.effective_chat, update.effective_message
    if not chat or not msg:
        return
    try:
        raw = jr_get_setting("cmdemoji_" + name, "")
        if not raw:
            return
        emoji_id, fallback = json.loads(raw)
        if not str(emoji_id).isdigit():
            return
        sent = await context.bot.send_message(
            chat.id,
            '<tg-emoji emoji-id="%s">%s</tg-emoji>' % (emoji_id, _html.escape(fallback)),
            parse_mode="HTML",
            message_thread_id=msg.message_thread_id if msg.is_topic_message else None,
        )
        seconds = _cmd_emoji_delete_seconds()
        if seconds and sent:
            # Runs in the background so the command is not held up.
            context.application.create_task(_delete_later(sent, seconds))
    except (ValueError, TypeError, TelegramError) as exc:
        log.warning("Command emoji not sent: %s", exc)


def with_command_emoji(name, callback):
    @_functools.wraps(callback)
    async def runner(update, context):
        result = await callback(update, context)
        await _send_command_emoji(update, context, name)
        return result
    return runner

