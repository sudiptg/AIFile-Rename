"""Persistence layer.

* Default backend: a local JSON file (``DATA_DIR/database.json``) - fine for a VPS.
* Optional backend: MongoDB (set ``MONGO_URI``) - REQUIRED on Render Free because its
  filesystem is wiped on every restart / redeploy / spin-down.

All data lives in memory and is flushed in the background (debounced), so handlers stay fast.
An old ``database.json`` from the previous bot version is migrated automatically.
"""
import asyncio
import copy
import json
import logging
import os
import shutil
from pathlib import Path

import config

log = logging.getLogger("database")
_DOC_ID = "botdata"


def _default_global() -> dict:
    return {
        "auth_users": [],
        "admins": [],     # v3.1: friends the owner trusts with /auth, /addgroup, /stats ...
        "chats": {},      # v3.1: authorised groups  {"-100123": {"by": uid, "title": "...", "members": True}}
        "max_tasks": config.MAX_CONCURRENT_TASKS,
        "parallel_chosen": False,  # v3.2: True once an admin picked the number of parallel files himself
        "public": config.PUBLIC_MODE,  # v3.2: public (everyone) / private (authorised users only) - set with /mode
        "banned": [],              # v3.2: users blocked in public mode (admins can not be banned)
        "stats": {"done": 0, "failed": 0, "bytes": 0},
    }


class Database:
    def __init__(self) -> None:
        self.data = {"users": {}, "global": _default_global()}
        self.backend = "json"
        self._client = None
        self._coll = None
        self._dirty = False
        self._lock = asyncio.Lock()
        self._flusher = None

    # ------------------------------------------------------------------ #
    # Loading
    # ------------------------------------------------------------------ #
    async def connect(self) -> None:
        raw = None
        if config.MONGO_URI:
            try:
                from pymongo import AsyncMongoClient

                self._client = AsyncMongoClient(config.MONGO_URI, serverSelectionTimeoutMS=8000)
                self._coll = self._client[config.MONGO_DB_NAME]["bot_data"]
                doc = await self._coll.find_one({"_id": _DOC_ID})
                raw = (doc or {}).get("data") or {}
                self.backend = "mongodb"
            except Exception as exc:
                log.error("MongoDB unavailable (%s). Falling back to the local JSON file.", exc)
                self._coll = None
                self._client = None
        if not raw:
            raw = await asyncio.to_thread(self._read_json)
        self._merge(raw or {})
        log.info("Database ready (backend=%s, users=%d)", self.backend, len(self.data["users"]))

    @staticmethod
    def _read_json() -> dict:
        for path in (config.DB_FILE, Path("database.json")):  # second one = legacy location
            if path.is_file():
                try:
                    return json.loads(path.read_text(encoding="utf-8"))
                except Exception as exc:
                    log.error("Could not read %s: %s", path, exc)
        return {}

    def _merge(self, raw: dict) -> None:
        if "user_settings" in raw or "metadata_db" in raw or "autorename_format" in raw:
            raw = self._migrate_legacy(raw)
        users = raw.get("users", {})
        glob = raw.get("global", {})
        self.data = {"users": users, "global": {**_default_global(), **glob}}  # old keys are kept, new ones added
        self.data["global"]["stats"] = {**_default_global()["stats"], **self.data["global"].get("stats", {})}
        if not isinstance(self.data["global"].get("chats"), dict):
            self.data["global"]["chats"] = {}
        if not isinstance(self.data["global"].get("admins"), list):
            self.data["global"]["admins"] = []
        if not isinstance(self.data["global"].get("banned"), list):
            self.data["global"]["banned"] = []

    @staticmethod
    def _migrate_legacy(raw: dict) -> dict:
        users: dict = {}
        for uid, old in raw.get("user_settings", {}).items():
            settings = dict(old)
            if isinstance(settings.get("sub"), str):
                settings["sub"] = settings["sub"] == "on"
            users.setdefault(uid, {})["settings"] = settings
        for uid, meta in raw.get("metadata_db", {}).items():
            users.setdefault(uid, {})["metadata"] = meta
        for uid, fmt in raw.get("autorename_format", {}).items():
            users.setdefault(uid, {})["rename_format"] = fmt
        log.info("Migrated legacy database.json (%d users)", len(users))
        return {"users": users, "global": {}}

    # ------------------------------------------------------------------ #
    # Saving
    # ------------------------------------------------------------------ #
    def touch(self) -> None:
        """Mark data as changed; a debounced background flush will persist it."""
        self._dirty = True
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        if self._flusher is None or self._flusher.done():
            self._flusher = loop.create_task(self._delayed_flush())

    async def _delayed_flush(self) -> None:
        await asyncio.sleep(1.5)
        await self.flush()

    async def flush(self) -> None:
        async with self._lock:
            if not self._dirty:
                return
            self._dirty = False
            snapshot = json.dumps(self.data, ensure_ascii=False)
            try:
                if self._coll is not None:
                    await self._coll.replace_one(
                        {"_id": _DOC_ID}, {"_id": _DOC_ID, "data": json.loads(snapshot)}, upsert=True
                    )
                else:
                    await asyncio.to_thread(self._write_json, snapshot)
            except Exception as exc:
                self._dirty = True
                log.error("Could not save database: %s", exc)

    @staticmethod
    def _write_json(payload: str) -> None:
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = config.DB_FILE.with_suffix(".tmp")
        tmp.write_text(payload, encoding="utf-8")
        if config.DB_FILE.is_file():  # keep the previous version as a safety copy
            try:
                shutil.copy2(config.DB_FILE, config.DB_FILE.with_suffix(".bak"))
            except OSError:
                pass
        os.replace(tmp, config.DB_FILE)

    async def close(self) -> None:
        await self.flush()
        if self._client is not None:
            try:
                await self._client.close()
            except Exception:
                pass

    # ------------------------------------------------------------------ #
    # Accessors
    # ------------------------------------------------------------------ #
    def user(self, uid) -> dict:
        record = self.data["users"].setdefault(str(uid), {})
        record.setdefault("settings", {})
        record.setdefault("metadata", {})
        record.setdefault("rename_format", "")
        record.setdefault("thumb_file_id", "")
        record.setdefault("stats", {"files": 0, "bytes": 0})
        return record

    def settings(self, uid) -> dict:
        """Live settings dict (defaults filled in). Call ``touch()`` after changing it."""
        current = self.user(uid)["settings"]
        for key, value in config.DEFAULT_SETTINGS.items():
            current.setdefault(key, copy.deepcopy(value))
        return current

    # ------------------------------------------------------------------ #
    # Access control: owner > admins > authorised users (+ authorised groups)
    # ------------------------------------------------------------------ #
    @staticmethod
    def is_owner(uid) -> bool:
        return int(uid) == int(config.OWNER_ID)

    def is_admin(self, uid) -> bool:
        uid = int(uid)
        return self.is_owner(uid) or uid in config.ADMIN_USERS or uid in self.data["global"]["admins"]

    def is_authorized(self, uid) -> bool:
        """May this user use the bot? Admins always; banned users never; everyone else when the bot is public."""
        uid = int(uid)
        if self.is_admin(uid):
            return True
        if self.is_banned(uid):
            return False
        return bool(self.is_public() or uid in config.AUTH_USERS or uid in self.data["global"]["auth_users"])

    def is_privileged(self, uid) -> bool:
        """Owner / admins / users the owner authorised by hand - not limited by the public-mode caps."""
        uid = int(uid)
        return self.is_admin(uid) or uid in config.AUTH_USERS or uid in self.data["global"]["auth_users"]

    # ---- public / private mode ----
    def is_public(self) -> bool:
        return bool(self.data["global"].get("public", config.PUBLIC_MODE))

    def set_public(self, value: bool) -> None:
        self.data["global"]["public"] = bool(value)
        self.touch()

    # ---- bans (public mode) ----
    def is_banned(self, uid) -> bool:
        return int(uid) in self.data["global"]["banned"]

    def ban(self, uid: int) -> bool:
        if self.is_admin(uid) or uid in self.data["global"]["banned"]:
            return False
        self.data["global"]["banned"].append(uid)
        self.touch()
        return True

    def unban(self, uid: int) -> bool:
        if uid in self.data["global"]["banned"]:
            self.data["global"]["banned"].remove(uid)
            self.touch()
            return True
        return False

    def ban_list(self) -> list:
        return list(self.data["global"]["banned"])

    def auth_list(self) -> list:
        return list(self.data["global"]["auth_users"])

    def add_auth(self, uid: int) -> None:
        if uid not in self.data["global"]["auth_users"]:
            self.data["global"]["auth_users"].append(uid)
            self.touch()

    def remove_auth(self, uid: int) -> bool:
        if uid in self.data["global"]["auth_users"]:
            self.data["global"]["auth_users"].remove(uid)
            self.touch()
            return True
        return False

    # ---- admins ----
    def admin_list(self) -> list:
        return list(self.data["global"]["admins"])

    def add_admin(self, uid: int) -> bool:
        if self.is_owner(uid) or uid in self.data["global"]["admins"]:
            return False
        self.data["global"]["admins"].append(uid)
        self.touch()
        return True

    def remove_admin(self, uid: int) -> bool:
        if uid in self.data["global"]["admins"]:
            self.data["global"]["admins"].remove(uid)
            self.touch()
            return True
        return False

    # ---- groups ----
    def chat_list(self) -> dict:
        return dict(self.data["global"]["chats"])

    def chat_info(self, chat_id):
        return self.data["global"]["chats"].get(str(chat_id))

    def add_chat(self, chat_id, by: int, title: str = "") -> None:
        record = self.data["global"]["chats"].get(str(chat_id), {})
        record.update({"by": int(by), "title": title or record.get("title", ""), "members": record.get("members", True)})
        self.data["global"]["chats"][str(chat_id)] = record
        self.touch()

    def remove_chat(self, chat_id) -> bool:
        if self.data["global"]["chats"].pop(str(chat_id), None) is not None:
            self.touch()
            return True
        return False

    def set_chat_members(self, chat_id, allowed: bool) -> None:
        record = self.chat_info(chat_id)
        if record is not None:
            record["members"] = bool(allowed)
            self.touch()

    def record_result(self, uid, ok: bool, nbytes: int = 0) -> None:
        stats = self.data["global"]["stats"]
        stats["done" if ok else "failed"] += 1
        if ok:
            stats["bytes"] += nbytes
            user_stats = self.user(uid)["stats"]
            user_stats["files"] += 1
            user_stats["bytes"] += nbytes
        self.touch()


db = Database()
