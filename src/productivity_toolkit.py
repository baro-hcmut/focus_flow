import ctypes
import threading
import time
import uuid

if __package__:
    from .logger import get_logger
else:
    from logger import get_logger

_logger = get_logger("focus_flow.toolkit")
_MAX_TEXT_LEN = 500


def _clean_text(text) -> str:
    return str(text or "").strip()[:_MAX_TEXT_LEN]


def enable_dark_titlebar(window):
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            hwnd = window.winfo_id()
        val = ctypes.c_int(1)
        res = ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
        if res != 0:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(val), ctypes.sizeof(val))
    except Exception as exc:
        _logger.debug("enable_dark_titlebar skipped: %s", exc)


class MicroChecklist:
    """Manages dynamic user tasks per session, completion states, active focus index, and spent time."""

    def __init__(self, initial_tasks=None, active_index=0):
        self._lock = threading.RLock()
        self.current_tasks = [
            self._normalize_task(t)
            for t in (initial_tasks or [])
            if isinstance(t, dict) and _clean_text(t.get("text", ""))
        ]
        self.session_history = {}  # session_num -> list of tasks
        self.session_task_times = {}  # task_text -> seconds spent in current active session
        self.active_index = 0
        self._ensure_valid_active_index(preferred=active_index)

    @staticmethod
    def _normalize_task(item) -> dict:
        task_id = str(item.get("id") or "").strip() or uuid.uuid4().hex
        try:
            spent = max(0, int(item.get("spent_seconds", 0) or 0))
        except (TypeError, ValueError):
            spent = 0
        return {
            "id": task_id,
            "text": _clean_text(item.get("text", "")),
            "done": bool(item.get("done", False)),
            "spent_seconds": spent,
        }

    def _ensure_valid_active_index(self, preferred=None):
        n = len(self.current_tasks)
        if n == 0:
            self.active_index = 0
            return
        try:
            idx = self.active_index if preferred is None else int(preferred or 0)
        except (TypeError, ValueError):
            idx = 0
        if 0 <= idx < n and not self.current_tasks[idx]["done"]:
            self.active_index = idx
            return
        first_unfinished = next((i for i, t in enumerate(self.current_tasks) if not t["done"]), None)
        if first_unfinished is not None:
            self.active_index = first_unfinished
        else:
            self.active_index = max(0, min(n - 1, idx))

    def _find_index_by_id(self, task_id) -> int:
        target = str(task_id or "").strip()
        if not target:
            return -1
        for i, task in enumerate(self.current_tasks):
            if task.get("id") == target:
                return i
        return -1

    @property
    def tasks(self):
        with self._lock:
            return [dict(t) for t in self.current_tasks]

    def get_tasks(self):
        return self.tasks

    def add_task(self, text):
        clean = _clean_text(text)
        if not clean:
            return False
        with self._lock:
            had_unfinished = any(not t["done"] for t in self.current_tasks)
            self.current_tasks.append({
                "id": uuid.uuid4().hex,
                "text": clean,
                "done": False,
                "spent_seconds": 0,
            })
            if not had_unfinished:
                self.active_index = len(self.current_tasks) - 1
            return True

    def delete_task(self, index):
        with self._lock:
            if 0 <= index < len(self.current_tasks):
                del self.current_tasks[index]
                if index < self.active_index:
                    self.active_index -= 1
                self._ensure_valid_active_index()
                return True
            return False

    def delete_task_by_id(self, task_id) -> bool:
        with self._lock:
            idx = self._find_index_by_id(task_id)
            if idx < 0:
                return False
            return self.delete_task(idx)

    def update_task_text(self, index, text):
        with self._lock:
            if 0 <= index < len(self.current_tasks):
                clean = _clean_text(text)
                if clean:
                    old_text = self.current_tasks[index]["text"]
                    self.current_tasks[index]["text"] = clean
                    if old_text != clean and old_text in self.session_task_times:
                        prev_sec = self.session_task_times.pop(old_text)
                        self.session_task_times[clean] = self.session_task_times.get(clean, 0) + prev_sec
                    return True
            return False

    def update_task_text_by_id(self, task_id, text) -> bool:
        with self._lock:
            idx = self._find_index_by_id(task_id)
            if idx < 0:
                return False
            return bool(self.update_task_text(idx, text))

    def set_task_done(self, index, done):
        with self._lock:
            if 0 <= index < len(self.current_tasks):
                new_done = bool(done)
                self.current_tasks[index]["done"] = new_done
                if new_done and index == self.active_index:
                    self._ensure_valid_active_index()
                elif not new_done and (
                    not (0 <= self.active_index < len(self.current_tasks))
                    or self.current_tasks[self.active_index]["done"]
                ):
                    self.active_index = index
                return new_done
            return False

    def toggle_task(self, index):
        with self._lock:
            if 0 <= index < len(self.current_tasks):
                new_done = not self.current_tasks[index]["done"]
                return self.set_task_done(index, new_done)
            return False

    def toggle_task_by_id(self, task_id) -> bool:
        with self._lock:
            idx = self._find_index_by_id(task_id)
            if idx < 0:
                return False
            return self.toggle_task(idx)

    def set_active_task(self, index):
        with self._lock:
            idx = int(index)
            if 0 <= idx < len(self.current_tasks):
                self.active_index = idx
                return True
            return False

    def set_active_task_by_id(self, task_id) -> bool:
        with self._lock:
            idx = self._find_index_by_id(task_id)
            if idx < 0:
                return False
            return self.set_active_task(idx)

    def tick_active_task(self, seconds=1):
        """Adds `seconds` to the current unfinished active focus task and session accumulator."""
        with self._lock:
            if not self.current_tasks:
                return None
            self._ensure_valid_active_index()
            if not (0 <= self.active_index < len(self.current_tasks)):
                return None
            task = self.current_tasks[self.active_index]
            if task["done"]:
                return None
            inc = max(1, int(seconds))
            task["spent_seconds"] = int(task.get("spent_seconds", 0)) + inc
            t_text = task["text"]
            self.session_task_times[t_text] = int(self.session_task_times.get(t_text, 0)) + inc
            return {
                "active_index": self.active_index,
                "times": [t["spent_seconds"] for t in self.current_tasks],
            }

    def get_session_tasks_breakdown(self):
        """Returns sorted list of goal time entries tracked in the current session."""
        with self._lock:
            done_map = {t["text"]: bool(t.get("done", False)) for t in self.current_tasks}
            items = []
            for text, sec in self.session_task_times.items():
                if sec > 0 and text:
                    items.append({
                        "text": text,
                        "seconds": int(sec),
                        "done": done_map.get(text, False),
                    })
            items.sort(key=lambda x: x["seconds"], reverse=True)
            return items

    def reset_session_times(self):
        with self._lock:
            self.session_task_times = {}

    def deduct_active_time(self, seconds):
        """Subtracts AFK idle seconds from active task & session accumulator, clamped >= 0."""
        dec = max(0, int(seconds or 0))
        if dec <= 0:
            return None
        with self._lock:
            if not self.current_tasks:
                return None
            idx = self.active_index if 0 <= self.active_index < len(self.current_tasks) else 0
            task = self.current_tasks[idx]
            task["spent_seconds"] = max(0, int(task.get("spent_seconds", 0)) - dec)
            t_text = task["text"]
            if t_text in self.session_task_times:
                self.session_task_times[t_text] = max(0, int(self.session_task_times[t_text]) - dec)
            return {
                "active_index": idx,
                "times": [t["spent_seconds"] for t in self.current_tasks],
            }

    def load_custom_tasks(self, task_texts):
        """Replaces current checklist with a user-saved preset list of task strings."""
        with self._lock:
            cleaned = [_clean_text(t) for t in (task_texts or []) if _clean_text(t)]
            self.current_tasks = [
                {"id": uuid.uuid4().hex, "text": t, "done": False, "spent_seconds": 0}
                for t in cleaned
            ]
            self.active_index = 0
            return self.tasks

    def clear_all(self):
        with self._lock:
            self.current_tasks = []
            self.active_index = 0

    def load_preset(self, preset_name):
        with self._lock:
            presets = {
                "study": [
                    "Đọc lý thuyết & nắm ý chính bài học",
                    "Giải các bài tập mẫu & ví dụ minh họa",
                    "Tự làm bài tự luyện & soát lại lỗi",
                ],
                "dev": [
                    "Phân tích yêu cầu & thiết kế logic",
                    "Code tính năng trọng tâm & unit test",
                    "Refactor mã nguồn & kiểm tra edge cases",
                ],
                "writing": [
                    "Lập dàn ý chi tiết luận điểm",
                    "Viết bản thảo liên tục không xóa",
                    "Biên tập câu từ & hoàn thiện văn bản",
                ],
                "empty": [],
            }
            if preset_name in presets:
                self.current_tasks = [
                    {"id": uuid.uuid4().hex, "text": t, "done": False, "spent_seconds": 0}
                    for t in presets[preset_name]
                ]
            self.active_index = 0
            return self.tasks

    def get_progress(self):
        with self._lock:
            total = len(self.current_tasks)
            if total == 0:
                return 0, 0
            done = sum(1 for t in self.current_tasks if t["done"])
            return done, total

    def archive_current_session(self, session_num):
        with self._lock:
            self.session_history[session_num] = [dict(t) for t in self.current_tasks]

    def reset_for_new_session(self, session_num):
        with self._lock:
            if not self.current_tasks:
                self.current_tasks = [
                    {"id": uuid.uuid4().hex, "text": f"Nhiệm vụ 1 của Ca #{session_num}", "done": False, "spent_seconds": 0},
                    {"id": uuid.uuid4().hex, "text": f"Nhiệm vụ 2 của Ca #{session_num}", "done": False, "spent_seconds": 0},
                ]
            else:
                for t in self.current_tasks:
                    if not t.get("id"):
                        t["id"] = uuid.uuid4().hex
                    t["done"] = False
            self._ensure_valid_active_index()


class BrainDumpManager:
    """Thread-safe manager for quick thought capture notes with stable IDs."""

    def __init__(self, initial_notes=None):
        self._lock = threading.RLock()
        self._notes = [
            self._normalize_note(n)
            for n in (initial_notes or [])
            if isinstance(n, dict) and _clean_text(n.get("text", ""))
        ]

    @staticmethod
    def _normalize_note(item) -> dict:
        note_id = str(item.get("id") or "").strip() or uuid.uuid4().hex
        return {
            "id": note_id,
            "time": str(item.get("time") or time.strftime("%H:%M")),
            "text": _clean_text(item.get("text", "")),
            "resolved": bool(item.get("resolved", False)),
            "type": str(item.get("type") or "manual"),
        }

    @property
    def notes(self):
        with self._lock:
            return [dict(n) for n in self._notes]

    @notes.setter
    def notes(self, value):
        with self._lock:
            self._notes = [
                self._normalize_note(n)
                for n in (value or [])
                if isinstance(n, dict) and _clean_text(n.get("text", ""))
            ]

    def _find_index_by_id(self, note_id) -> int:
        target = str(note_id or "").strip()
        if not target:
            return -1
        for i, note in enumerate(self._notes):
            if note.get("id") == target:
                return i
        return -1

    def add_note(self, text, note_type="manual"):
        clean = _clean_text(text)
        if not clean:
            return False
        with self._lock:
            self._notes.insert(0, {
                "id": uuid.uuid4().hex,
                "time": time.strftime("%H:%M"),
                "text": clean,
                "resolved": False,
                "type": str(note_type or "manual"),
            })
            return True

    def delete_note(self, index):
        with self._lock:
            if 0 <= index < len(self._notes):
                del self._notes[index]
                return True
            return False

    def delete_note_by_id(self, note_id) -> bool:
        with self._lock:
            idx = self._find_index_by_id(note_id)
            if idx < 0:
                return False
            del self._notes[idx]
            return True

    def toggle_resolved(self, index):
        with self._lock:
            if 0 <= index < len(self._notes):
                self._notes[index]["resolved"] = not self._notes[index]["resolved"]
                return self._notes[index]["resolved"]
            return False

    def toggle_resolved_by_id(self, note_id) -> bool:
        with self._lock:
            idx = self._find_index_by_id(note_id)
            if idx < 0:
                return False
            self._notes[idx]["resolved"] = not self._notes[idx]["resolved"]
            return self._notes[idx]["resolved"]

    def pop_note_text(self, idx_or_id):
        """Finds a note by id first, then by integer index; removes and returns its text or None."""
        with self._lock:
            idx = self._find_index_by_id(idx_or_id)
            if idx < 0:
                try:
                    parsed = int(idx_or_id)
                    if 0 <= parsed < len(self._notes):
                        idx = parsed
                except (TypeError, ValueError):
                    idx = -1
            if 0 <= idx < len(self._notes):
                note = self._notes.pop(idx)
                return note.get("text", "")
            return None

    def get_notes(self):
        with self._lock:
            return [dict(n) for n in self._notes]

    def clear_all(self):
        with self._lock:
            self._notes = []

    def clear_resolved(self):
        with self._lock:
            self._notes = [n for n in self._notes if not n.get("resolved", False)]

    def clear(self):
        self.clear_all()

    def get_stats(self):
        with self._lock:
            total = len(self._notes)
            resolved = sum(1 for n in self._notes if n.get("resolved", False))
            detected = sum(1 for n in self._notes if n.get("type") == "detected")
            return {
                "total": total,
                "resolved": resolved,
                "unresolved": total - resolved,
                "detected": detected,
            }
