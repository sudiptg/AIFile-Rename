"""Every panel (text + colourful keyboard) shown by the bot lives here."""
import os

import config
import tools
from database import db
from tasks import BATCHES, TASKS, limiter
from utils import COLOR_MODE, btn, esc, format_bytes, kb, shorten, uptime

SAMPLE_NAME = "Naruto.Shippuden.S02E15.1080p.WEB-DL.x265.mkv"
THUMB_LABELS = {"smart": "Smart", "frame": "Frame", "off": "Off"}
STATE_LABELS = {"queued": "⏳ queued", "downloading": "📥 downloading", "processing": "⚙️ processing", "uploading": "📤 uploading"}


def _onoff(value: bool):
    return ("ON", "success") if value else ("OFF", "danger")


def _db_label() -> str:
    if config.IS_RENDER and db.backend == "json":
        return "json ⚠️ temporary - set MONGO_URI"
    return db.backend


def _fmt(uid) -> str:
    return db.user(uid)["rename_format"] or config.DEFAULT_RENAME_FORMAT


def role_of(uid) -> str:
    if db.is_owner(uid):
        return "owner"
    return "admin" if db.is_admin(uid) else "user"


ROLE_LABELS = {"owner": "👑 Owner", "admin": "👮 Admin", "user": "👤 User"}


def mode_label() -> str:
    return "🌐 Public" if db.is_public() else "🔒 Private"


def parallel_label(value: int = None) -> str:
    value = limiter.limit if value is None else value
    return "ALL at once" if value == 0 else str(value)


def _link_buttons(include_support: bool = True) -> list:
    """Support / Updates / Donate buttons that open a link (hidden when the link is not configured)."""
    rows = []
    first = []
    if include_support and config.SUPPORT_LINK:
        first.append(btn("💬 Support", style="success", url=config.SUPPORT_LINK))
    if config.UPDATES_LINK:
        first.append(btn("📢 Updates", style="danger", url=config.UPDATES_LINK))
    if first:
        rows.append(first)
    if config.DONATE_LINK:
        rows.append([btn("💖 Donate", style="success", url=config.DONATE_LINK)])
    return rows


# --------------------------------------------------------------------------- #
# Start / help
# --------------------------------------------------------------------------- #
def start_panel(role: str, name: str = ""):
    """The welcome card (shown with a picture): what the bot does, the current mode and colourful buttons."""
    hello = f"Hello, <b>{esc(shorten(name, 24))}</b>!" if name else "Hello!"
    text = (
        f"✨ <b>Welcome to {esc(config.BOT_NAME)}</b> ✨\n"
        f"{hello}\n"
        "<blockquote>⚡ The smart auto-rename bot for anime &amp; series\n"
        "🎯 Reads <b>quality · season · episode</b> from any file name\n"
        "🧼 Wipes the <b>old metadata</b> and writes yours\n"
        "🌄 <b>HD cover</b> + sharp thumbnail on every video\n"
        "📦 <b>Unlimited batches</b> - many files run together\n"
        "🔗 <b>Turbo leech</b> - direct links at full speed</blockquote>\n"
        f"🔓 <b>Mode:</b> {mode_label()}    {ROLE_LABELS.get(role, ROLE_LABELS['user'])}\n"
        "📤 <i>Send me files - or paste direct links - to begin.</i>"
    )
    support = btn("💬 Support", style="success", url=config.SUPPORT_LINK) if config.SUPPORT_LINK \
        else btn("💬 Support", "go:support", "success")
    rows = [
        [btn("⚙️ Settings", "go:settings", "primary"), btn("📖 Help", "go:help", "success")],
        [btn("ℹ️ About", "go:about", "primary"), support],
    ]
    rows += _link_buttons(include_support=False)
    rows.append([btn("🏷 Metadata", "go:metadata", "primary"), btn("✏️ Rename Format", "go:rename", "success")])
    last = [btn("📋 Queue", "go:queue", "primary")]
    if role in ("owner", "admin"):
        last.append(btn("🛠 Admin Panel", "go:admin", "danger"))
    rows.append(last)
    rows.append([btn("❌ Close", "x:close", "danger")])
    return text, kb(rows)


def help_panel(role: str = "user"):
    text = (
        "📖 <b>Help &amp; Guide</b>\n"
        "<blockquote><b>How it works</b>\n"
        "1️⃣ Set a format with /autorename\n"
        "2️⃣ Send files (as many as you like) or paste direct links\n"
        "3️⃣ I download, rename, <b>wipe the old metadata</b>, write yours and upload - all files together, "
        "with <b>ONE</b> live panel.</blockquote>\n"
        "<b>🧠 Understood automatically</b>\n"
        "<blockquote>🎞 <b>Quality:</b> <code>1080p</code> <code>q144</code> <code>720</code> <code>1920x1080</code> "
        "<code>[480]</code> <code>4k</code> <code>FHD</code>\n"
        "📺 <b>Episode:</b> <code>E05</code> <code>Ep 7</code> <code>episode_1</code> <code>- 12</code> <code>2x08</code>\n"
        "🍿 <b>Season:</b> <code>S02</code> <code>season 1</code> <code>season_2_</code> <code>2nd season</code></blockquote>\n"
        "<b>🛠 Commands</b>\n"
        "<blockquote>/autorename - rename format\n"
        "/rename - rename one file by hand (reply to it)\n"
        "/l - leech links (many at once, one per line)\n"
        "/settings - output, thumbnail, cover, upload order\n"
        "/metadata - your metadata tags\n"
        "/thumb - your custom picture\n"
        "/queue - running &amp; waiting files\n"
        "/cancel - cancel files · or tap the <code>/cancel_...</code> link on a card\n"
        "/about · /ping</blockquote>\n"
        "<b>🔗 Turbo leech</b>\n"
        "<blockquote>• <code>/l link</code> or just paste links (one per line)\n"
        "• <code>link | My New Name</code> - custom name\n"
        "• 16 connections per file; slower servers are retried automatically</blockquote>\n"
        "<b>📦 Batches</b>\n"
        "<blockquote>• No limit on the number of files\n"
        "• They are sorted by episode and run together\n"
        "• Settings ▸ <b>Upload order</b>: Fast (as ready) or Ordered (episode order)</blockquote>"
    )
    if role in ("owner", "admin"):
        text += (
            "\n<b>👮 Admin tools</b>\n"
            "<blockquote>/admin · /stats · /auth · /unauth · /addgroup · /removegroup\n"
            "/ban · /unban · /banned" + ("\n/mode · /addadmin · /removeadmin · /restart" if role == "owner" else "") +
            "</blockquote>"
        )
    rows = [[btn("⚙️ Settings", "go:settings", "primary"), btn("ℹ️ About", "go:about", "success")]]
    rows += _link_buttons()
    rows.append([btn("❌ Close", "x:close", "danger")])
    return text, kb(rows)


def about_panel():
    parallel = parallel_label()
    lines = [
        f"🔖 <b>Version:</b> v{config.VERSION}",
        f"⏱ <b>Uptime:</b> {uptime()}",
        f"🔓 <b>Mode:</b> {mode_label()}",
        f"⚙️ <b>Parallel files:</b> {parallel}",
        f"🌐 <b>Host:</b> {esc(config.PLATFORM)}",
        f"🎨 <b>Buttons:</b> {'native colours' if 'native' in COLOR_MODE else 'emoji colours'}",
    ]
    text = (
        f"ℹ️ <b>About {esc(config.BOT_NAME)}</b>\n"
        f"<blockquote>{chr(10).join(lines)}</blockquote>\n"
        "<b>✨ Features</b>\n"
        "<blockquote>• Smart quality / season / episode reader\n"
        "• Auto &amp; manual rename • Old-metadata wipe\n"
        "• 320px thumbnail + HD cover • Original audio kept (no re-encode)\n"
        "• Unlimited batches • Turbo leech (aria2)\n"
        "• Admins, groups, public / private mode</blockquote>"
    )
    if config.ABOUT_TEXT:
        text += f"\n<i>{esc(config.ABOUT_TEXT)}</i>"
    rows = _link_buttons()
    rows.append([btn("📖 Help", "go:help", "primary"), btn("❌ Close", "x:close", "danger")])
    return text, kb(rows)


def support_panel():
    owner_link = f'<a href="tg://user?id={config.OWNER_ID}">the owner</a>'
    if config.SUPPORT_LINK:
        body = "Tap <b>Support</b> below and ask your question - we reply as soon as we can."
    else:
        body = f"Message {owner_link} and describe your problem. Send the file name and what you expected."
    text = (
        "💬 <b>Support</b>\n"
        f"<blockquote>{body}</blockquote>\n"
        "<i>Tip: /help explains every command, and /about shows the bot version.</i>"
    )
    rows = _link_buttons()
    rows.append([btn("📖 Help", "go:help", "primary"), btn("❌ Close", "x:close", "danger")])
    return text, kb(rows)


def mode_panel(is_owner: bool):
    public = db.is_public()
    text = (
        "🔓 <b>Bot Mode</b>\n"
        f"<blockquote><b>Now:</b> {mode_label()}</blockquote>\n"
        "<b>🔒 Private</b> - only you, admins and users you add with /auth can use the bot.\n"
        "<b>🌐 Public</b> - everybody can use it. To protect your server, one stranger may run at most "
        f"<b>{config.PUBLIC_USER_PARALLEL}</b> files at a time and queue <b>{config.PUBLIC_MAX_FILES}</b>. "
        "You can block a user with /ban.\n"
        "<i>Owner, admins and /auth users are never limited.</i>"
    )
    rows = []
    if is_owner:
        label = "🔒 Switch to Private" if public else "🌐 Switch to Public"
        rows.append([btn(label, "a:mode:toggle", "danger" if public else "success")])
    rows.append([btn("🛠 Admin", "a:main", "primary"), btn("❌ Close", "x:close", "danger")])
    return text, kb(rows)


def ping_text(milliseconds: float) -> str:
    quality = "🟢 Excellent" if milliseconds < 300 else ("🟡 Good" if milliseconds < 800 else "🔴 Slow")
    return (
        "🏓 <b>Pong!</b>\n"
        f"┃⚡ Latency: <code>{milliseconds:.0f} ms</code>  {quality}\n"
        f"┃⏱ Uptime: {uptime()}\n"
        f"└🏃 Active files: {len(TASKS)}"
    )


def banned_text() -> str:
    users = db.ban_list()
    if not users:
        return "🚫 <b>Banned users</b>\n<blockquote>Nobody is banned.</blockquote>\n<code>/ban user_id</code> · <code>/unban user_id</code>"
    shown = "\n".join(f"• <code>{u}</code>" for u in users[:50])
    more = f"\n<i>... and {len(users) - 50} more</i>" if len(users) > 50 else ""
    return f"🚫 <b>Banned users</b> ({len(users)})\n<blockquote>{shown}{more}</blockquote>\n<code>/unban user_id</code>"


def prompt_panel(title: str, hint: str, cancel_target: str):
    text = (
        f"✏️ <b>{esc(title)}</b>\n<blockquote>{hint}</blockquote>\n"
        "<i>Send the new value now, or tap Cancel. Send</i> <code>-</code> <i>to clear it.</i>"
    )
    return text, kb([[btn("❌ Cancel", cancel_target, "danger")]])


def confirm_panel(question: str, yes_data: str, no_data: str):
    text = f"⚠️ <b>Are you sure?</b>\n<blockquote>{question}</blockquote>"
    return text, kb([[btn("✅ Yes, do it", yes_data, "success"), btn("✖️ No", no_data, "danger")]])


def manual_prompt(name: str, suggestion: str, left: int, named: int):
    """Shown for every file while Rename mode = Manual (or /rename without a name)."""
    text = (
        f"✏️ <b>Send the new name</b>   <i>file {named + 1} of {named + left}</i>\n"
        f"<code>{esc(shorten(name, 70))}</code>\n\n"
        f"<blockquote>🤖 <b>Auto name would be</b>\n<code>{esc(shorten(suggestion, 90))}</code></blockquote>\n"
        "<i>Type the name now (the extension is added for you). You may use</i> "
        "<code>{title}</code> <code>{season}</code> <code>{episode}</code> <code>{quality}</code>"
    )
    rows = [[btn("🤖 Use auto name", "man:auto", "success"), btn("⏭ Skip file", "man:skip", "primary")]]
    if left > 1:
        rows.append([btn(f"⚡ Auto name for all {left}", "man:autoall", "success")])
    rows.append([btn("🛑 Cancel all", "man:cancel", "danger")])
    return text, kb(rows)


def rename_usage(uid):
    st = db.settings(uid)
    mode = "Manual" if st["rename_mode"] == "manual" else "Auto"
    text = (
        "✏️ <b>Rename</b>\n"
        "<blockquote><b>Reply to a file</b> with:\n"
        "<code>/rename My New Name</code> - uses exactly this name\n"
        "<code>/rename</code> - the bot asks you for the name</blockquote>\n"
        f"<b>Rename mode now:</b> {mode}\n"
        "<i>Auto = the format from /autorename · Manual = the bot asks the name of every file you send.</i>"
    )
    rows = [[btn(f"✏️ Rename mode: {mode}", "s:rmode:rename", "primary")],
            [btn("✏️ Rename Format", "s:fmt", "success"), btn("❌ Close", "x:close", "danger")]]
    return text, kb(rows)


# --------------------------------------------------------------------------- #
# Settings
# --------------------------------------------------------------------------- #
def settings_main(uid):
    st, user = db.settings(uid), db.user(uid)
    sub_label, sub_style = _onoff(st["sub"])
    wipe_label, wipe_style = _onoff(st["wipe_meta"])
    cover_label, cover_style = _onoff(st["cover"])
    audio_label = config.AUDIO_LANGUAGES.get(st["audio"], ("All tracks",))[0]
    mode_label = "Video" if st["mode"] == "video" else "Document"
    rmode = "Manual" if st["rename_mode"] == "manual" else "Auto"
    order_label = "Ordered (episode order)" if st["upload_order"] == "ordered" else "Fast (as soon as ready)"
    custom = " + custom" if user["thumb_file_id"] else ""
    text = (
        "⚙️ <b>Settings</b>\n"
        "<blockquote>Fine-tune how your files are renamed, processed and uploaded.</blockquote>\n"
        f"🎬 <b>Upload as:</b> {mode_label}\n"
        f"✏️ <b>Rename mode:</b> {rmode}\n"
        f"🎵 <b>Audio:</b> {audio_label}   📝 <b>Subtitles:</b> {sub_label}\n"
        f"🖼 <b>Thumbnail:</b> {THUMB_LABELS[st['thumb_mode']]}{custom}   🌄 <b>HD cover:</b> {cover_label}\n"
        f"🏷 <b>Metadata:</b> {'ON' if st['meta_enabled'] else 'OFF'}   🧼 <b>Wipe old:</b> {wipe_label}\n"
        f"⏱ <b>Upload order:</b> {order_label}\n"
        f"✏️ <b>Format:</b> <code>{esc(shorten(_fmt(uid), 60))}</code>"
    )
    rows = [
        [btn(f"🎬 Upload as: {mode_label}", "s:mode", "primary")],
        [btn(f"✏️ Rename: {rmode}", "s:rmode", "primary"), btn(f"🧼 Wipe old meta: {wipe_label}", "s:wipe", wipe_style)],
        [btn(f"🎵 Audio: {audio_label}", "s:audio", "primary"), btn(f"📝 Subs: {sub_label}", "s:sub", sub_style)],
        [btn("🖼 Thumbnail", "s:thumb", "primary"), btn(f"🌄 HD Cover: {cover_label}", "s:cover", cover_style)],
        [btn(f"⏱ Upload: {'Ordered' if st['upload_order'] == 'ordered' else 'Fast'}", "s:uorder", "primary"),
         btn("💬 Caption", "s:cap", "primary")],
        [btn("✏️ Rename Format", "s:fmt", "success")],
        [btn("🏷 Metadata", "m:open", "success"), btn("🧰 Advanced", "s:adv", "primary")],
        [btn("♻️ Reset", "s:reset", "danger"), btn("❌ Close", "x:close", "danger")],
    ]
    return text, kb(rows)


def audio_panel(uid):
    current = db.settings(uid)["audio"]
    text = (
        "🎵 <b>Audio Track Filter</b>\n"
        "<blockquote>Keep only the chosen language. If a file has no track in that language, "
        "all tracks are kept so you never get a silent video.</blockquote>"
    )
    buttons = []
    for key, (label, _) in config.AUDIO_LANGUAGES.items():
        selected = key == current
        buttons.append(btn(f"✅ {label}" if selected else label, f"s:audio:{key}", "success" if selected else None))
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows.append([btn("🔙 Back", "s:main")])
    return text, kb(rows)


def thumb_panel(uid):
    st, user = db.settings(uid), db.user(uid)
    has_custom = bool(user["thumb_file_id"])
    cover_label, cover_style = _onoff(st["cover"])
    text = (
        "🖼 <b>Thumbnail &amp; HD Cover</b>\n"
        f"<blockquote>Custom picture: <b>{'saved ✅' if has_custom else 'not set'}</b>\n"
        "📷 Send a photo to this chat to set it. <b>Send it as a File</b> (not compressed) for the sharpest result.</blockquote>\n"
        "<b>Every video gets two pictures</b>\n"
        f"• <b>Thumbnail</b> - small (Telegram limit 320px), top JPEG quality\n"
        f"• <b>HD cover</b> - big ({config.COVER_SIZE}px) picture on the video: <b>{cover_label}</b>\n\n"
        "<b>Modes</b>\n"
        "• <b>Smart</b> - your custom picture, else a video frame\n"
        "• <b>Frame</b> - always a frame from the video\n"
        "• <b>Off</b> - no picture at all"
    )
    mode_buttons = []
    for key, label in THUMB_LABELS.items():
        selected = st["thumb_mode"] == key
        mode_buttons.append(btn(f"✅ {label}" if selected else label, f"s:tmode:{key}", "success" if selected else "primary"))
    rows = [mode_buttons, [btn(f"🌄 HD Cover: {cover_label}", "s:cover:thumb", cover_style)]]
    if has_custom:
        rows.append([btn("🗑 Delete custom picture", "s:thumb:del", "danger")])
    rows.append([btn("🔙 Back", "s:main")])
    return text, kb(rows)


def caption_panel(uid):
    template = db.settings(uid)["caption"]
    preview = tools.build_caption(template, "Naruto S02E15 1080p.mkv", 734003200, 1440, 1920, 1080)
    text = (
        "💬 <b>Custom Caption</b>\n"
        f"<blockquote>Template: <code>{esc(template or config.DEFAULT_CAPTION)}</code></blockquote>\n"
        f"<b>Preview</b>\n{preview}\n\n"
        "<b>Variables:</b> <code>{filename}</code> <code>{size}</code> <code>{duration}</code> <code>{resolution}</code>\n"
        "<i>HTML tags like &lt;b&gt;, &lt;i&gt;, &lt;code&gt;, &lt;blockquote&gt; are supported.</i>"
    )
    rows = [
        [btn("✏️ Set Caption", "s:cap:set", "success"), btn("♻️ Reset", "s:cap:reset", "danger")],
        [btn("🔙 Back", "s:main")],
    ]
    return text, kb(rows)


def rename_panel(uid):
    fmt = _fmt(uid)
    st = db.settings(uid)
    tests = ["Naruto q144 1080.mkv", "Naruto season 1 Episode 1.mkv", "Naruto episode_1_season_2_.mkv"]
    sample = tools.build_new_name(SAMPLE_NAME, fmt, st["remove_words"], bare_quality=st["bare_quality"])
    extra = "\n".join(
        f"<code>{esc(shorten(t, 30))}</code> ➜ <code>{esc(shorten(tools.build_new_name(t, fmt, st['remove_words'], bare_quality=st['bare_quality']), 40))}</code>"
        for t in tests
    )
    text = (
        "✏️ <b>Auto-Rename Format</b>\n"
        f"<blockquote>Current: <code>{esc(fmt)}</code>\n"
        f"Preview: <code>{esc(sample)}</code>\n"
        f"<i>from</i> <code>{esc(SAMPLE_NAME)}</code></blockquote>\n"
        f"<b>More examples</b>\n<blockquote>{extra}</blockquote>\n"
        "<b>Variables</b>\n"
        "<code>{title}</code> <code>{season}</code> <code>{episode}</code> <code>{quality}</code> "
        "<code>{year}</code> <code>{codec}</code> <code>{original}</code>\n\n"
        "<i>Missing values (e.g. no season) are removed automatically.</i>\n"
        "Quick set: <code>/autorename [FlyTon] {title} S{season}E{episode} {quality}</code>"
    )
    rows = [
        [btn("✏️ Set Format", "s:fmt:set", "success"), btn("♻️ Default", "s:fmt:reset", "danger")],
        [btn("⚙️ Settings", "s:main"), btn("❌ Close", "x:close", "danger")],
    ]
    return text, kb(rows)


def advanced_panel(uid):
    st = db.settings(uid)
    del_label, del_style = _onoff(st["delete_source"])
    chap_label, chap_style = _onoff(st["keep_chapters"])
    bare_label, bare_style = _onoff(st["bare_quality"])
    words = ", ".join(st["remove_words"]) or "none"
    text = (
        "🧰 <b>Advanced</b>\n"
        f"<blockquote>🗑 <b>Auto-delete source:</b> {del_label}\n"
        f"📖 <b>Keep chapters</b> (when wiping old metadata)<b>:</b> {chap_label}\n"
        f"🔢 <b>Lone number = quality</b> (<code>Naruto 720</code> ➜ 720p)<b>:</b> {bare_label}\n"
        f"🚫 <b>Remove words:</b> <code>{esc(shorten(words, 80))}</code></blockquote>\n"
        "<i>Remove words are stripped from the original file name before renaming "
        "(site names, tags, spam...).</i>"
    )
    rows = [
        [btn(f"🗑 Delete source: {del_label}", "s:adv:delsrc", del_style)],
        [btn(f"📖 Keep chapters: {chap_label}", "s:adv:chap", chap_style)],
        [btn(f"🔢 Lone number = quality: {bare_label}", "s:adv:bare", bare_style)],
        [btn("🚫 Set Remove Words", "s:adv:words", "primary"), btn("🧹 Clear", "s:adv:wclear", "danger")],
        [btn("🔙 Back", "s:main")],
    ]
    return text, kb(rows)


# --------------------------------------------------------------------------- #
# Metadata
# --------------------------------------------------------------------------- #
def metadata_panel(uid):
    meta = db.user(uid)["metadata"]
    st = db.settings(uid)
    enabled = st["meta_enabled"]

    def value(key):
        stored = meta.get(key)
        return f"<code>{esc(shorten(stored, 40))}</code>" if stored else "<i>not set</i>"

    lines = [f"🔄 <b>Change All:</b> {value('all')}"]
    lines += [f"{emoji} <b>{label}:</b> {value(key)}" for key, label, emoji in config.METADATA_FIELDS]
    text = (
        "🏷 <b>Metadata Engine</b>\n"
        f"<blockquote>{chr(10).join(lines)}</blockquote>\n"
        f"🧼 <b>Wipe old metadata:</b> {'ON' if st['wipe_meta'] else 'OFF'} - the uploader's old tags, comments, "
        "track names and chapters are removed first, then YOUR tags are written (audio/subtitle languages are kept).\n"
        "<i>'Change All' fills every tag that has no value of its own. 'Set Multiple' saves many tags in one message.</i>"
    )
    label, style = _onoff(enabled)
    wipe_label, wipe_style = _onoff(st["wipe_meta"])
    rows = [[btn(f"🏷 Metadata: {label}", "m:toggle", style), btn(f"🧼 Wipe old: {wipe_label}", "m:wipe", wipe_style)],
            [btn("🔄 Change All", "m:edit:all", "success"), btn("📋 Set Multiple", "m:bulk", "success")]]
    fields = [btn(f"{emoji} {name}", f"m:edit:{key}", "primary") for key, name, emoji in config.METADATA_FIELDS]
    rows += [fields[i:i + 2] for i in range(0, len(fields), 2)]
    rows.append([btn("🧹 Reset All", "m:reset", "danger"), btn("⚙️ Settings", "s:main")])
    rows.append([btn("❌ Close", "x:close", "danger")])
    return text, kb(rows)


# --------------------------------------------------------------------------- #
# Queue / admin / groups / stats
# --------------------------------------------------------------------------- #
def queue_panel(uid, is_admin: bool):
    tasks = sorted((t for t in TASKS.values() if t.batch is None and (is_admin or t.user_id == uid)), key=lambda t: t.seq)
    batches = sorted((b for b in BATCHES.values() if not b.finished and (is_admin or b.user_id == uid)), key=lambda b: b.seq)
    if not tasks and not batches:
        return "📋 <b>Queue</b>\n<blockquote>No active files right now. Send me some files!</blockquote>", kb(
            [[btn("🔄 Refresh", "q:refresh", "primary"), btn("❌ Close", "x:close", "danger")]]
        )
    lines, rows = [], []
    for batch in batches[:5]:
        finished = sum(1 for t in batch.tasks if t.result)
        lines.append(f"📦 <b>Batch #{batch.batch_id}</b> - {finished}/{batch.total} done · "
                     f"{len(batch.running())} running · {batch.waiting()} waiting\n└ /cancel_b{batch.token}")
        rows.append([btn(f"🛑 Cancel batch #{batch.batch_id}", f"b:cancel:{batch.batch_id}", "danger")])
    for t in tasks[:10]:
        lines.append(f"{STATE_LABELS.get(t.state, t.state)} <code>#{t.task_id}</code> "
                     f"<b>{esc(shorten(t.name, 30))}</b>\n└ /cancel_{t.token}")
    for t in tasks[:6]:
        rows.append([btn(f"❌ Cancel #{t.task_id}", f"t:cancel:{t.task_id}", "danger")])
    text = f"📋 <b>Queue</b> ({len(TASKS)} files)\n" + "\n".join(lines)
    rows.append([btn("🔄 Refresh", "q:refresh", "primary"), btn("🛑 Cancel All", "q:all", "danger")])
    rows.append([btn("❌ Close", "x:close", "danger")])
    return text, kb(rows)


def admin_panel(is_owner: bool):
    users = len(db.data["users"])
    auth = db.auth_list()
    banned = len(db.ban_list())
    text = (
        "🛠 <b>Admin Panel</b>\n"
        f"<blockquote>🔓 <b>Mode:</b> {mode_label()}\n"
        f"👥 <b>Users:</b> {users}   🔐 <b>Authorized:</b> {len(auth) + len(config.AUTH_USERS)}   🚫 <b>Banned:</b> {banned}\n"
        f"👮 <b>Admins:</b> {len(db.admin_list()) + len(config.ADMIN_USERS)}   💬 <b>Groups:</b> {len(db.chat_list())}\n"
        f"⚙️ <b>Parallel files:</b> {parallel_label()}   🏃 <b>Running:</b> {limiter.active}\n"
        f"💾 <b>Database:</b> {_db_label()}   🌐 <b>Host:</b> {esc(config.PLATFORM)}</blockquote>\n"
        "<i>Tap a number to choose how many files run at the same time. <b>ALL</b> starts every file together - "
        "the bot still checks the free disk space first. There is no limit on how many files you can send.</i>\n"
        "<code>/auth id</code> · <code>/unauth id</code> · <code>/ban id</code> · <code>/unban id</code> · <code>/addgroup</code>"
        + (" · <code>/addadmin id</code>" if is_owner else "")
    )
    current = limiter.limit
    choices = [n for n in config.PARALLEL_CHOICES]
    numbers = [btn(f"✅ {n}" if current == n else str(n), f"a:conc:{n}", "success" if current == n else "primary") for n in choices]
    rows = [numbers[i:i + 4] for i in range(0, len(numbers), 4)]
    rows.append([btn("✅ ♾ ALL at once" if current == 0 else "♾ ALL at once", "a:conc:0", "success" if current == 0 else "danger")])
    if is_owner:
        mode_text = "🌐 Public ➜ tap for Private" if db.is_public() else "🔒 Private ➜ tap for Public"
        rows.append([btn(mode_text, "a:mode:toggle", "success" if db.is_public() else "danger")])
    rows.append([btn("📊 Stats", "a:stats", "primary"), btn("💬 Groups", "a:groups", "primary")])
    rows.append([btn("🚫 Banned", "a:banned", "primary"), btn("📋 Queue", "q:refresh", "primary")])
    if is_owner:
        rows.append([btn("👮 Admins", "a:admins", "primary"), btn("♻️ Restart", "a:restart", "danger")])
    rows.append([btn("❌ Close", "x:close", "danger")])
    return text, kb(rows)


def groups_panel():
    chats = db.chat_list()
    if not chats:
        text = ("💬 <b>Groups</b>\n<blockquote>No group yet.\n1. Add me to your group\n2. Send <code>/addgroup</code> there "
                "(as an admin of this bot)\n3. In @BotFather: <code>/setprivacy</code> ➜ <b>Disable</b> "
                "(or make me a group admin) so I can see files.</blockquote>")
        return text, kb([[btn("🔙 Back", "a:main"), btn("❌ Close", "x:close", "danger")]])
    lines, rows = [], []
    for chat_id, info in list(chats.items())[:10]:
        who = "everyone" if info.get("members", True) else "admins only"
        lines.append(f"💬 <b>{esc(shorten(info.get('title') or chat_id, 28))}</b>\n<code>{chat_id}</code> · {who}")
        label = "👥 Everyone" if info.get("members", True) else "🔒 Admins only"
        rows.append([btn(label, f"a:gm:{chat_id}", "primary"), btn("🗑 Remove", f"a:gdel:{chat_id}", "danger")])
    text = "💬 <b>Groups</b>\n<blockquote>" + "\n".join(lines) + "</blockquote>\n<i>Tap the first button to choose who may send files in that group.</i>"
    rows.append([btn("🔙 Back", "a:main"), btn("❌ Close", "x:close", "danger")])
    return text, kb(rows)


def admins_panel():
    admins = sorted(set(db.admin_list()) | set(config.ADMIN_USERS))
    lines = [f"👑 <code>{config.OWNER_ID}</code> (owner)"] + [f"👮 <code>{a}</code>" for a in admins]
    text = (
        "👮 <b>Admins</b>\n"
        f"<blockquote>{chr(10).join(lines)}</blockquote>\n"
        "<b>Admins can:</b> use /auth /unauth /addgroup /removegroup /stats and the admin panel.\n"
        "<b>Only you can:</b> add / remove admins and restart.\n"
        "<code>/addadmin id</code> · <code>/removeadmin id</code>"
    )
    return text, kb([[btn("🔙 Back", "a:main"), btn("❌ Close", "x:close", "danger")]])


def group_added_text():
    return (
        "👋 <b>Hello! I am an auto-rename bot.</b>\n"
        "<blockquote>An admin of this bot must send <code>/addgroup</code> here to activate me in this group.\n"
        "Then everyone in the group can send files and I rename them.</blockquote>\n"
        "<i>If I do not see files: make me a group admin or disable privacy in @BotFather.</i>"
    )


def stats_panel():
    stats = db.data["global"]["stats"]
    lines = [
        f"┃⏱ Uptime: {uptime()}",
        f"┃✅ Done: {stats['done']}   ❌ Failed: {stats['failed']}",
        f"┃📤 Processed: {format_bytes(stats['bytes'])}",
        f"┃👥 Users: {len(db.data['users'])}   🏃 Active: {len(TASKS)}   ⚙️ Parallel: {parallel_label()}",
        f"┃🔓 Mode: {mode_label()}",
        f"┃💾 Database: {_db_label()}",
        f"└🌐 Host: {esc(config.PLATFORM)}   🔖 v{config.VERSION}   🐍 PID {os.getpid()}",
    ]
    text = "📊 <b>Bot Statistics</b>\n" + "\n".join(lines) + "\n\n" + tools.stats_block(len(TASKS))
    return text, kb([[btn("🔄 Refresh", "a:stats", "primary"), btn("🛠 Admin", "a:main")],
                     [btn("❌ Close", "x:close", "danger")]])
