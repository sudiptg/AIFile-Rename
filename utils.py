"""Small shared helpers: text formatting and the colourful button factory."""
import html
import inspect
import shutil
import time

from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import config

# --------------------------------------------------------------------------- #
# Colourful buttons
#
# Telegram (Bot API 9.4+) supports coloured inline buttons:
#   primary = blue, success = green, danger = red.
# The installed Pyrogram fork must expose ``InlineKeyboardButton(style=...)``
# (e.g. ``pyrotgfork``). On forks without it (e.g. ``pyrofork``) the bot falls
# back automatically to coloured emoji dots so the UI still looks colourful.
# --------------------------------------------------------------------------- #
try:
    from pyrogram.enums import ButtonStyle
except Exception:  # pragma: no cover - depends on installed fork
    ButtonStyle = None

NATIVE_COLORS = False
if ButtonStyle is not None:
    try:
        NATIVE_COLORS = "style" in inspect.signature(InlineKeyboardButton.__init__).parameters
    except (TypeError, ValueError):
        NATIVE_COLORS = False

COLOR_MODE = "native colored buttons" if NATIVE_COLORS else "emoji colored buttons (fallback)"
_DOTS = {"success": "🟢", "danger": "🔴", "primary": "🔵"}


def btn(text: str, data: str = None, style: str = None, url: str = None) -> InlineKeyboardButton:
    """Create an inline button. ``style`` is one of: primary, success, danger or None."""
    kwargs = {"url": url} if url else {"callback_data": data}
    if style and NATIVE_COLORS:
        member = getattr(ButtonStyle, style.upper(), None)
        if member is not None:
            try:
                return InlineKeyboardButton(text, style=member, **kwargs)
            except TypeError:
                pass
    if style in _DOTS:
        text = f"{_DOTS[style]} {text}"
    return InlineKeyboardButton(text, **kwargs)


def kb(rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(rows)


# --------------------------------------------------------------------------- #
# Text helpers
# --------------------------------------------------------------------------- #
def esc(text) -> str:
    return html.escape(str(text), quote=False)


def shorten(text, limit: int = 40) -> str:
    text = str(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def format_bytes(size) -> str:
    size = float(size or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} B" if unit == "B" else f"{size:.2f} {unit}"
        size /= 1024
    return "0 B"


def format_time(seconds) -> str:
    seconds = int(max(0, seconds or 0))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h {minutes}m {secs}s"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def bar(percent: float, width: int = 12) -> str:
    filled = max(0, min(width, int(width * percent / 100)))
    return "▰" * filled + "▱" * (width - filled)


def bar_cells(percent: float, width: int = 14) -> str:
    """Progress bar in the classic style: ``[■■■■▤□□□□□□□□□]`` (▤ = the cell that is currently filling)."""
    percent = max(0.0, min(100.0, float(percent or 0)))
    position = width * percent / 100
    full = width if percent >= 100 else int(position)
    cells = "■" * full
    if full < width:
        if position - full > 0:
            cells += "▤" + "□" * (width - full - 1)
        else:
            cells += "□" * (width - full)
    return f"[{cells}]"


def format_eta(seconds) -> str:
    """``1h, 2m, 3s`` / ``10m, 19s`` / ``5s`` - the style of the progress card."""
    seconds = int(max(0, seconds or 0))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    parts = []
    if hours:
        parts.append(f"{hours}h")
    if hours or minutes:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return ", ".join(parts)


def folder_size(folder) -> int:
    """Total size in bytes of all files below ``folder`` (0 when it does not exist)."""
    try:
        return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())
    except OSError:
        return 0


def format_speed(bytes_per_second) -> str:
    return f"{format_bytes(bytes_per_second)}/s"


def uptime() -> str:
    return format_time(time.time() - config.START_TIME)


def uptime_long() -> str:
    """``1d, 13h, 59m, 43s`` (days / hours only when needed)."""
    seconds = int(max(0, time.time() - config.START_TIME))
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if days or hours:
        parts.append(f"{hours}h")
    if days or hours or minutes:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return ", ".join(parts)


# --------------------------------------------------------------------------- #
# Server statistics (CPU / RAM / disk / network) shown under every progress card
# --------------------------------------------------------------------------- #
def _read_int(path: str):
    try:
        with open(path, encoding="utf-8") as handle:
            return int(handle.read().strip())
    except (OSError, ValueError):
        return None


def _stat_value(path: str, key: str) -> int:
    try:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                name, _, value = line.partition(" ")
                if name == key:
                    return int(value)
    except (OSError, ValueError):
        pass
    return 0


def container_memory():
    """Return (used, limit) bytes of THIS container (cgroup v2 / v1), or None when unlimited.

    psutil would show the whole host machine, which is misleading on Render / Docker.
    Page cache is excluded, like ``docker stats`` does.
    """
    layouts = (
        ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory.stat", "inactive_file"),
        ("/sys/fs/cgroup/memory/memory.limit_in_bytes", "/sys/fs/cgroup/memory/memory.usage_in_bytes",
         "/sys/fs/cgroup/memory/memory.stat", "total_inactive_file"),
    )
    for limit_path, used_path, stat_path, cache_key in layouts:
        limit, used = _read_int(limit_path), _read_int(used_path)  # "max" -> None (no limit)
        if limit and used is not None and limit < (1 << 50):
            return max(0, used - _stat_value(stat_path, cache_key)), limit
    return None


_NET = {"t": 0.0, "rx": 0, "tx": 0, "dl": 0.0, "ul": 0.0}


def net_speeds():
    """Download / upload speed (bytes per second) of the whole server, averaged since the last look."""
    try:
        import psutil
        counters = psutil.net_io_counters()
    except Exception:
        return 0.0, 0.0
    now = time.time()
    if not _NET["t"]:
        _NET.update(t=now, rx=counters.bytes_recv, tx=counters.bytes_sent)
    elif now - _NET["t"] >= 1.0:
        window = now - _NET["t"]
        _NET["dl"] = max(0.0, (counters.bytes_recv - _NET["rx"]) / window)
        _NET["ul"] = max(0.0, (counters.bytes_sent - _NET["tx"]) / window)
        _NET.update(t=now, rx=counters.bytes_recv, tx=counters.bytes_sent)
    return _NET["dl"], _NET["ul"]


try:  # prime the counters: the first reading of psutil.cpu_percent / net_io is always 0
    import psutil as _psutil

    _psutil.cpu_percent(interval=None)
    net_speeds()
except Exception:  # pragma: no cover - psutil missing
    _psutil = None


def system_stats() -> dict:
    """CPU %, RAM %, free disk, disk-used %, server up-time and network speeds. Never raises."""
    stats = {"cpu": 0.0, "ram": 0.0, "disk_free": 0, "disk_pct": 0.0, "uptime": uptime_long(), "dl": 0.0, "ul": 0.0}
    try:
        usage = shutil.disk_usage(str(config.DOWNLOAD_DIR if config.DOWNLOAD_DIR.exists() else config.DATA_DIR))
        stats["disk_free"] = usage.free
        stats["disk_pct"] = usage.used * 100.0 / usage.total if usage.total else 0.0
    except Exception:
        pass
    memory = container_memory()
    if memory:
        used, limit = memory
        stats["ram"] = used * 100.0 / limit
    if _psutil is not None:
        try:
            stats["cpu"] = _psutil.cpu_percent(interval=None)
            if not memory:
                stats["ram"] = _psutil.virtual_memory().percent
        except Exception:
            pass
    stats["dl"], stats["ul"] = net_speeds()
    return stats
