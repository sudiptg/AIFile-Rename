"""Task model, global task registry and the concurrency limiter (queue)."""
import asyncio
import itertools
import secrets
import shutil
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

import config
from utils import folder_size


class TaskCancelled(Exception):
    """Raised when the user cancels a task."""


class UserError(Exception):
    """An expected error whose message is safe to show to the user."""


_sequence = itertools.count(1)
_batch_sequence = itertools.count(1)


@dataclass
class Task:
    user_id: int
    chat_id: int
    name: str
    source: str  # "telegram" | "url"
    client: object = None
    status_msg: object = None
    state: str = "queued"  # queued | downloading | processing | uploading
    seq: int = field(default_factory=lambda: next(_sequence))
    created: float = field(default_factory=time.time)
    started: float = 0.0
    last_edit: float = 0.0
    cancelled: bool = False
    proc: object = None  # running subprocess (aria2c / ffmpeg), if any
    notes: list = field(default_factory=list)  # warnings shown to the user after upload
    # ---- added in v3.1 ----
    settings_uid: int = 0          # whose settings are used (differs from user_id for group members)
    batch: object = None           # Batch this task belongs to (None = single file with its own panel)
    chips: str = ""                # e.g. "S01E05 - 1080p" shown on the progress panel
    progress: dict = field(default_factory=dict)  # {"action", "current", "total", "speed"}
    result: str = ""               # "", "done", "failed", "cancelled" (used by the batch summary)
    reason: str = ""               # failure reason (batch summary)
    # ---- added in v3.2 ----
    token: str = field(default_factory=lambda: secrets.token_hex(6))  # unguessable id for the /cancel_<token> link
    need_bytes: int = 0            # temp disk space this file may need (download + processed copy)
    privileged: bool = True        # False = a stranger in public mode (limited by PUBLIC_USER_PARALLEL)
    ordered_upload: bool = False   # True = the upload waits for the earlier files of the batch

    @property
    def task_id(self) -> str:
        return str(self.seq)

    def cancel(self) -> None:
        self.cancelled = True
        proc = self.proc
        if proc is not None and proc.returncode is None:
            try:
                proc.terminate()
            except ProcessLookupError:
                pass

    def check(self) -> None:
        if self.cancelled:
            raise TaskCancelled()


@dataclass
class Batch:
    """Several files sent together: ONE panel instead of one message per file."""
    chat_id: int
    user_id: int
    total: int
    client: object = None
    panel: object = None
    seq: int = field(default_factory=lambda: next(_batch_sequence))
    tasks: list = field(default_factory=list)
    created: float = field(default_factory=time.time)
    last_edit: float = 0.0
    finished: bool = False
    token: str = field(default_factory=lambda: secrets.token_hex(6))  # for the /cancel_b<token> link

    @property
    def batch_id(self) -> str:
        return str(self.seq)

    def count(self, result: str) -> int:
        return sum(1 for t in self.tasks if t.result == result)

    def running(self) -> list:
        return [t for t in self.tasks if t.state in ("downloading", "processing", "uploading") and not t.result]

    def waiting(self) -> int:
        return sum(1 for t in self.tasks if t.state == "queued" and not t.result)

    def cancel(self) -> None:
        for task in self.tasks:
            task.cancel()


BATCHES: dict = {}  # batch_id -> Batch (only while it has unfinished work)
TASKS: dict = {}  # task_id -> Task (queued + running)


def estimate_need(size: int) -> int:
    """Worst case temp space of one file: the download plus the processed copy. Unknown size = 600 MB."""
    return int(size * 2.1) if size and size > 0 else 600_000_000


def find_task(token: str):
    return next((t for t in TASKS.values() if t.token == token), None)


def find_batch(token: str):
    return next((b for b in BATCHES.values() if b.token == token), None)


def queue_position(task: Task) -> int:
    waiting = [t for t in TASKS.values() if t.state == "queued" and t.seq < task.seq]
    return len(waiting) + 1


class Limiter:
    """Runs up to ``limit`` files at once (``0`` = ALL at once).

    * Waiting files start in STRICT order of their sequence number (= the sorted episode order of a batch).
    * Public mode: one stranger can not occupy more than ``PUBLIC_USER_PARALLEL`` slots (owner / admins / authorised
      users are not limited), and a stranger who is at his limit never blocks the files of other people.
    * Disk guard: a file only starts when its worst-case temp space fits next to the files that already run, so
      "everything at once" can never fill the disk. The first file always runs.
    """

    def __init__(self, limit: int = 1) -> None:
        self.limit = max(0, int(limit))
        self.active = 0
        self._cond = None
        self._waiting: list = []
        self._running: list = []

    def _condition(self) -> asyncio.Condition:
        if self._cond is None:
            self._cond = asyncio.Condition()
        return self._cond

    @property
    def effective_limit(self) -> int:
        return self.limit if self.limit > 0 else 10 ** 9

    async def set_limit(self, value: int) -> None:
        cond = self._condition()
        async with cond:
            self.limit = max(0, int(value))
            cond.notify_all()

    async def wake(self) -> None:
        cond = self._condition()
        async with cond:
            cond.notify_all()

    def _user_ok(self, task: Task) -> bool:
        if task.privileged:
            return True
        mine = sum(1 for t in self._running if t.user_id == task.user_id)
        return mine < config.PUBLIC_USER_PARALLEL

    def _candidate(self):
        """The waiting file that is allowed to start next: the lowest sequence number among the eligible ones."""
        eligible = [t for t in self._waiting if not t.cancelled and self._user_ok(t)]
        return min(eligible, key=lambda t: t.seq) if eligible else None

    def _disk_ok(self, task: Task) -> bool:
        need = task.need_bytes
        if need <= 0 or not self._running:
            return True
        try:
            free = shutil.disk_usage(str(config.DOWNLOAD_DIR)).free
        except OSError:
            return True
        reserved = sum(t.need_bytes for t in self._running)
        capacity = free + folder_size(config.DOWNLOAD_DIR) - config.DISK_SAFETY_BYTES
        return reserved + need <= capacity

    def _can_start(self, task: Task) -> bool:
        return (self.active < self.effective_limit and self._user_ok(task)
                and self._candidate() is task and self._disk_ok(task))

    @asynccontextmanager
    async def slot(self, task: Task):
        cond = self._condition()
        async with cond:
            self._waiting.append(task)
            try:
                while not (task.cancelled or self._can_start(task)):
                    try:  # the timeout re-checks the disk guard even when nobody notifies
                        await asyncio.wait_for(cond.wait(), timeout=2.0)
                    except asyncio.TimeoutError:
                        pass
            finally:
                self._waiting.remove(task)
                cond.notify_all()  # the next task in line may now be the lowest one
            task.check()
            self.active += 1
            self._running.append(task)
        try:
            yield
        finally:
            async with cond:
                self.active -= 1
                if task in self._running:
                    self._running.remove(task)
                cond.notify_all()


limiter = Limiter(config.MAX_CONCURRENT_TASKS)
