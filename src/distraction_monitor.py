from collections import deque
import ctypes
from ctypes import wintypes
import re
import threading
import time

if __package__:
    from .config_manager import load_config, update_config
    from .logger import get_logger
else:
    from config_manager import load_config, update_config
    from logger import get_logger

_logger = get_logger("focus_flow.monitor")

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
try:
    powrprof = ctypes.windll.powrprof
except Exception as exc:
    powrprof = None
    _logger.debug("powrprof unavailable: %s", exc)

# Declare full Win32 ctypes argtypes/restype for 64-bit handle safety
user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND

user32.IsHungAppWindow.argtypes = [wintypes.HWND]
user32.IsHungAppWindow.restype = wintypes.BOOL

user32.InternalGetWindowText.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.InternalGetWindowText.restype = ctypes.c_int

user32.SendMessageTimeoutW.argtypes = [
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
    wintypes.UINT,
    wintypes.UINT,
    ctypes.POINTER(ctypes.c_size_t),
]
user32.SendMessageTimeoutW.restype = ctypes.c_ssize_t

user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD

kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE

kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL

kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

if powrprof is not None:
    powrprof.CallNtPowerInformation.argtypes = [
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.ULONG,
        ctypes.c_void_p,
        wintypes.ULONG,
    ]
    powrprof.CallNtPowerInformation.restype = ctypes.c_long

# Study keywords in titles
STUDY_KEYWORDS = [
    "bài giảng", "bai giang", "toán", "toan", "vật lý", "vat ly", "hóa học", "hoa hoc",
    "tiếng anh", "tieng anh", "ielts", "toeic", "lập trình", "lap trinh", "python",
    "javascript", "typescript", "c++", "react", "docker", "sql", "github", "stackoverflow",
    "leetcode", "hackerrank", "codeforces", "mdn", "w3schools",
    "lecture", "tutorial", "khoá học", "khoa hoc", "khóa học", "course",
    "ôn thi", "on thi", "giáo trình", "giao trinh", "tài liệu", "tai lieu",
    "vi phân", "vi phan", "tích phân", "tich phan", "đạo hàm", "dao ham",
    "ma trận", "ma tran", "đại số", "dai so", "xác suất", "xac suat",
    "thống kê", "thong ke", "giải tích", "giai tich", "giải thuật", "giai thuat",
    "cấu trúc dữ liệu", "cau truc du lieu", "mạch điện", "mach dien",
    "giải đề", "giai de", "chữa đề", "chua de", "chương ", "chuong ",
    "cs50", "3blue1brown", "khan academy", "freecodecamp", "28tech",
    "hocmai", "học mãi", "tuyensinh247", "organic chemistry tutor", "mit opencourseware",
    "nhóm học", "classroom", "meet", "zoom", "teams", "drive", "docs", "sheets",
    "slides", "word", "excel", "powerpoint", "pdf", "acrobat", "foxit", "sumatra",
    "obsidian", "notion", "anki", "chatgpt", "gemini", "claude", "coursera", "edx", "udemy",
]

# Known desktop study / dev / productivity processes checked before entertainment substrings
PRODUCTIVITY_PROCS = {
    "code.exe": "VS Code / IDE",
    "devenv.exe": "Visual Studio",
    "pycharm64.exe": "PyCharm",
    "pycharm.exe": "PyCharm",
    "idea64.exe": "IntelliJ IDEA",
    "webstorm64.exe": "WebStorm",
    "clion64.exe": "CLion",
    "goland64.exe": "GoLand",
    "rider64.exe": "JetBrains Rider",
    "cursor.exe": "Cursor IDE",
    "windsurf.exe": "Windsurf IDE",
    "sublime_text.exe": "Sublime Text",
    "notepad++.exe": "Notepad++",
    "notepad.exe": "Notepad",
    "obsidian.exe": "Obsidian",
    "notion.exe": "Notion",
    "anki.exe": "Anki",
    "winword.exe": "Microsoft Word",
    "excel.exe": "Microsoft Excel",
    "powerpnt.exe": "PowerPoint",
    "onenote.exe": "OneNote",
    "acrobat.exe": "Đọc tài liệu PDF",
    "acrord32.exe": "Đọc tài liệu PDF",
    "foxitpdfreader.exe": "Đọc tài liệu PDF",
    "foxitreader.exe": "Đọc tài liệu PDF",
    "sumatrapdf.exe": "Đọc tài liệu PDF",
    "windowsterminal.exe": "Windows Terminal",
    "wt.exe": "Windows Terminal",
    "powershell.exe": "PowerShell",
    "pwsh.exe": "PowerShell",
    "cmd.exe": "Command Prompt",
    "mintty.exe": "Git Bash / Terminal",
    "figma.exe": "Figma",
    "zoom.exe": "Zoom",
    "teams.exe": "Microsoft Teams",
    "ms-teams.exe": "Microsoft Teams",
    "zotero.exe": "Zotero",
}

BROWSER_PROCS = {
    "chrome.exe",
    "msedge.exe",
    "firefox.exe",
    "brave.exe",
    "opera.exe",
    "coccoc.exe",
    "vivaldi.exe",
    "arc.exe",
}

# Domain/site-level buckets for browsers (checked before raw entertainment substrings for study/dev sites)
BROWSER_STUDY_BUCKETS = [
    ("site_github", "GitHub", "deep_work", ("github",)),
    ("site_stackoverflow", "StackOverflow", "online_study", ("stackoverflow", "stackexchange")),
    ("site_chatgpt", "ChatGPT", "online_study", ("chatgpt", "openai")),
    ("site_claude", "Claude AI", "online_study", ("claude.ai", " - claude")),
    ("site_gemini", "Google Gemini", "online_study", ("gemini.google", "google gemini")),
    ("site_google_docs", "Google Docs", "deep_work", ("google docs", "docs.google")),
    ("site_google_sheets", "Google Sheets", "deep_work", ("google sheets", "sheets.google")),
    ("site_google_slides", "Google Slides", "deep_work", ("google slides", "slides.google")),
    ("site_google_drive", "Google Drive", "online_study", ("google drive", "drive.google")),
    ("site_google_classroom", "Google Classroom", "online_study", ("classroom.google", "google classroom")),
    ("site_figma", "Figma", "deep_work", ("figma",)),
    ("site_notion", "Notion", "deep_work", ("notion",)),
    ("site_leetcode", "LeetCode", "online_study", ("leetcode",)),
    ("site_hackerrank", "HackerRank", "online_study", ("hackerrank",)),
    ("site_codeforces", "Codeforces", "online_study", ("codeforces",)),
    ("site_coursera", "Coursera", "online_study", ("coursera",)),
    ("site_udemy", "Udemy", "online_study", ("udemy",)),
    ("site_edx", "edX", "online_study", ("edx",)),
    ("site_khan", "Khan Academy", "online_study", ("khan academy",)),
    ("site_mdn", "MDN Web Docs", "online_study", ("mdn web docs", "developer.mozilla")),
    ("site_w3schools", "W3Schools", "online_study", ("w3schools",)),
    ("site_colab", "Google Colab", "deep_work", ("google colab", "colab.research")),
    ("site_kaggle", "Kaggle", "online_study", ("kaggle",)),
    ("site_google_meet", "Google Meet", "online_study", ("meet.google", "google meet")),
    ("site_localhost", "Localhost / Dev", "deep_work", ("localhost", "127.0.0.1")),
]

# Explicit entertainment keywords
ENTERTAINMENT_KEYWORDS = [
    "tiktok", "shorts", "reels", "truyen", "manga", "manhwa", "comic", "anime",
    "steam", "genshin", "dota", "league of legends", "valorant", "csgo", "roblox",
    "game", "shopee", "lazada", "tiki", "netflix", "twitch", "bilibili", "weibo",
    "webtruyen", "truyenfull", "nettruyen", "truyenqq", "vuighe", "animehay",
]

# Keywords that require word-boundary matching to avoid substring false positives (e.g. pygame, ticket)
BOUNDARY_ENTERTAINMENT_KEYWORDS = {
    "game", "shorts", "reels", "comic", "manga", "manhwa", "anime", "tiki", "truyen",
}
_BOUNDARY_PATTERNS = {
    kw: re.compile(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])")
    for kw in BOUNDARY_ENTERTAINMENT_KEYWORDS
}
_DOMAIN_RE = re.compile(r"\b([a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|org|net|io|dev|edu|vn|ai|co|app))\b")

# Dual-use platforms (can be study or entertainment)
FLEXIBLE_PLATFORMS = [
    "youtube", "facebook", "fb.com", "reddit", "twitter", "x.com",
]

BROWSER_SUFFIXES = (
    " - google chrome", " - brave", " - microsoft edge", " - mozilla firefox",
    " - cốc cốc", " - opera", " - vivaldi",
)


def get_active_window_info():
    """
    Safely retrieves (raw_title, proc_name, hwnd) of the foreground window without blocking.
    Guaranteed not to hang even if a foreign application is frozen or unresponsive.
    """
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return "", "", None

        # 1. Skip immediately if the target window is hung to prevent freezing
        if user32.IsHungAppWindow(hwnd):
            return "", "", hwnd

        # 2. Retrieve window title safely without cross-thread deadlock
        raw_title = ""
        buff = ctypes.create_unicode_buffer(512)
        n = user32.InternalGetWindowText(hwnd, buff, 512)
        if n > 0:
            raw_title = buff.value.strip()
        else:
            SMTO_ABORTIFHUNG = 0x0002
            SMTO_BLOCK = 0x0001
            WM_GETTEXT = 0x000D
            res = ctypes.c_size_t(0)
            user32.SendMessageTimeoutW(
                hwnd,
                WM_GETTEXT,
                512,
                ctypes.addressof(buff),
                SMTO_ABORTIFHUNG | SMTO_BLOCK,
                60,
                ctypes.byref(res),
            )
            raw_title = buff.value.strip()

        # 3. Retrieve process name safely
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return raw_title, "", hwnd

        proc_name = ""
        h_proc = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if h_proc:
            try:
                name_buff = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(1024)
                if kernel32.QueryFullProcessImageNameW(h_proc, 0, name_buff, ctypes.byref(size)):
                    proc_name = name_buff.value.split("\\")[-1].lower()
            finally:
                kernel32.CloseHandle(h_proc)

        return raw_title, proc_name, hwnd
    except Exception as exc:
        _logger.debug("get_active_window_info error: %s", exc)
        return "", "", None


class DistractionMonitor:
    """
    Tracks productive study and off-task usage both per-session and daily.
    Distinguishes deep work, online study (YouTube/FB lectures), and entertainment.
    """

    def __init__(self, brain_dump_manager=None, on_barrier_trigger=None):
        self.brain_dump_manager = brain_dump_manager
        self.on_barrier_trigger = on_barrier_trigger

        self.is_monitoring = False
        self.barrier_enabled = True
        self.barrier_grace_seconds = 5
        self.allow_youtube_fb_study = False      # Global UI toggle: YouTube/FB study mode
        self.session_youtube_study_temp = False  # Per-session playlist unlock (auto-resets after session)
        self.custom_study_keywords = []          # User-defined channel/topic keywords

        self._thread = None
        self._stop_event = None
        self._data_lock = threading.RLock()

        # Daily tracking dictionaries
        self.usage_records = {}
        self.distraction_events = []
        self.total_tracked_seconds = 0
        self.completed_sessions_today = []

        # Current-session-only tracking dictionaries
        self.session_records = {}
        self.session_events = []
        self.session_total_seconds = 0
        self.session_start_time = time.strftime("%H:%M")
        self._session_tick_log = deque(maxlen=7200)

        # Per-video / per-window allowlists
        self.allowed_hwnds = set()
        self.allowed_video_titles = set()
        self.snoozed_hwnds = {}
        self.last_distraction_time = -9999.0
        self.in_distraction = False
        self._distraction_grace_since = None
        self._barrier_triggered_for_streak = False
        self.current_distracted_hwnd = None
        self.last_distracted_key = None
        self.last_distracted_title = ""
        self.last_active_hwnd = None
        self.last_active_proc = ""
        self.last_active_key = ""
        self.last_active_category = ""
        self.last_active_title = ""
        self._yt_homepage_since = None
        self._last_save_mono = time.monotonic()
        self.current_date = time.strftime("%Y-%m-%d")

        self._load_today_persisted_stats()

    def on_date_changed(self, new_date_str, preserve_session: bool = False):
        """Called when system clock rolls over past midnight."""
        try:
            with self._data_lock:
                old_date = self.current_date
            self.save_daily_stats(date_key=old_date)
            with self._data_lock:
                self.current_date = new_date_str
                self.usage_records = {}
                self.total_tracked_seconds = 0
                self.distraction_events = []
                self.completed_sessions_today = []
                if not preserve_session:
                    self._reset_session_unlocked()
            self._load_today_persisted_stats()
        except Exception as exc:
            _logger.exception("on_date_changed error: %s", exc)

    def _reset_session_unlocked(self):
        self.session_records = {}
        self.session_events = []
        self.session_total_seconds = 0
        self.session_start_time = time.strftime("%H:%M")
        self._session_tick_log.clear()
        self.session_youtube_study_temp = False
        self.in_distraction = False
        self._distraction_grace_since = None
        self._barrier_triggered_for_streak = False
        self.last_distracted_key = None
        self.last_distracted_title = ""
        self._yt_homepage_since = None
        self.allowed_hwnds.clear()
        self.snoozed_hwnds.clear()

    def start_monitoring(self):
        with self._data_lock:
            if self.session_total_seconds == 0:
                self.session_start_time = time.strftime("%H:%M")
            if self.is_monitoring and self._thread is not None and self._thread.is_alive():
                return
            stop_event = threading.Event()
            self._stop_event = stop_event
            self.is_monitoring = True
            self._last_save_mono = time.monotonic()
            self._thread = threading.Thread(target=self._worker_loop, args=(stop_event,), daemon=True)
            self._thread.start()

    def stop_monitoring(self):
        with self._data_lock:
            self.is_monitoring = False
            if self._stop_event is not None:
                self._stop_event.set()
            self._distraction_grace_since = None
            self._barrier_triggered_for_streak = False
        self.save_daily_stats()

    def reset_stats(self):
        """Resets only the active uncompleted session without wiping daily history."""
        with self._data_lock:
            self._reset_session_unlocked()

    def reset_current_session(self):
        """Alias used after archiving a completed session."""
        self.reset_stats()

    def set_barrier_grace_seconds(self, sec):
        """Configures grace period (seconds) before triggering barrier on new distraction."""
        try:
            val = max(0, min(60, int(sec)))
        except (TypeError, ValueError):
            val = 5
        with self._data_lock:
            self.barrier_grace_seconds = val

    def set_custom_study_keywords(self, keywords):
        if isinstance(keywords, str):
            raw_list = [k.strip().lower() for k in keywords.split(",")]
        elif isinstance(keywords, (list, tuple)):
            raw_list = [str(k).strip().lower() for k in keywords]
        else:
            raw_list = []

        parsed = []
        seen = set()
        for kw in raw_list:
            if len(kw) >= 2 and kw not in seen:
                seen.add(kw)
                parsed.append(kw)

        with self._data_lock:
            self.custom_study_keywords = parsed

    def allow_current_video_as_study(self):
        """Allows ONLY the specific video/page title that triggered the barrier."""
        with self._data_lock:
            clean_title = (self.last_distracted_title or "").strip().lower()
            if clean_title and clean_title != "youtube":
                self.allowed_video_titles.add(clean_title)
            elif self.current_distracted_hwnd:
                self.allowed_hwnds.add(self.current_distracted_hwnd)
            self.in_distraction = False
            self._distraction_grace_since = None
            self._barrier_triggered_for_streak = False
        return clean_title

    def allow_session_youtube_study(self):
        """Allows YouTube/FB for the remainder of the current focus session only."""
        with self._data_lock:
            self.session_youtube_study_temp = True
            self.in_distraction = False
            self._distraction_grace_since = None
            self._barrier_triggered_for_streak = False

    def is_youtube_fb_study_enabled(self) -> bool:
        """Returns True if YouTube/Facebook study mode is enabled globally or for this session."""
        with self._data_lock:
            return bool(self.allow_youtube_fb_study or self.session_youtube_study_temp)

    def snooze_hwnd(self, hwnd, duration_seconds=120):
        """Temporarily allow entertainment on this window for duration_seconds (e.g. 2 minutes)."""
        if hwnd:
            try:
                dur = max(1, int(duration_seconds or 120))
            except (TypeError, ValueError):
                dur = 120
            with self._data_lock:
                self.snoozed_hwnds[hwnd] = time.monotonic() + dur
                self.in_distraction = False
                self._distraction_grace_since = None
                self._barrier_triggered_for_streak = False

    def _migrate_legacy_records(self, records):
        """Splits legacy 'youtube' key into 'youtube_study' or 'youtube_ent' cleanly."""
        if not isinstance(records, dict):
            return {}
        if "youtube" in records:
            old = records.pop("youtube")
            cat = old.get("category", "entertainment")
            new_key = "youtube_study" if cat in ("online_study", "deep_work") else "youtube_ent"
            new_name = "YouTube • Học tập" if new_key == "youtube_study" else "YouTube • Giải trí"
            if new_key not in records:
                old["key"] = new_key
                old["name"] = new_name
                records[new_key] = old
            else:
                records[new_key]["seconds"] = records[new_key].get("seconds", 0) + old.get("seconds", 0)
        return records

    def _load_today_persisted_stats(self):
        """Loads today's accumulated tracking records and session snapshots from config.json."""
        try:
            cfg = load_config()
            self.set_custom_study_keywords(cfg.get("custom_study_keywords", []))
            self.set_barrier_grace_seconds(cfg.get("barrier_grace_seconds", 5))
            with self._data_lock:
                today_key = self.current_date or time.strftime("%Y-%m-%d")
            daily_usage = (cfg.get("daily_usage") or {}).get(today_key, {})
            if isinstance(daily_usage, dict) and daily_usage:
                records = self._migrate_legacy_records(dict(daily_usage.get("records") or {}))
                with self._data_lock:
                    self.usage_records = records
                    self.total_tracked_seconds = int(
                        daily_usage.get("total_seconds", sum(r.get("seconds", 0) for r in records.values())) or 0
                    )
                    self.distraction_events = list(daily_usage.get("events") or [])
                    self.completed_sessions_today = list(daily_usage.get("sessions_detail") or [])
        except Exception as exc:
            _logger.exception("_load_today_persisted_stats failed: %s", exc)

    def save_daily_stats(self, date_key=None):
        """Atomically merges today's accumulated web/app tracking records into config.json."""
        try:
            with self._data_lock:
                today_key = date_key or self.current_date or time.strftime("%Y-%m-%d")
                records_copy = {k: dict(v) for k, v in self.usage_records.items()}
                total_sec = int(self.total_tracked_seconds)
                events_copy = [dict(e) for e in self.distraction_events[-30:]]
                sessions_copy = [dict(s) for s in self.completed_sessions_today]

            def _mutator(cfg):
                daily_usage = cfg.get("daily_usage")
                if not isinstance(daily_usage, dict):
                    daily_usage = {}
                    cfg["daily_usage"] = daily_usage
                daily_usage[today_key] = {
                    "records": records_copy,
                    "total_seconds": total_sec,
                    "events": events_copy,
                    "sessions_detail": sessions_copy,
                }

            update_config(_mutator)
        except Exception as exc:
            _logger.exception("save_daily_stats failed: %s", exc)

    def archive_completed_session(self, session_num, actual_minutes, goal_text="", tasks_breakdown=None):
        """Snapshots the just-finished session into today's sessions_detail and resets session counters."""
        end_time_str = time.strftime("%H:%M")
        report = self.get_session_purity_stats(max(1, actual_minutes))
        cleaned_tasks = [
            {
                "text": str(t.get("text", "")).strip(),
                "seconds": max(0, int(t.get("seconds", 0) or 0)),
                "done": bool(t.get("done", False)),
            }
            for t in (tasks_breakdown or [])
            if isinstance(t, dict) and int(t.get("seconds", 0) or 0) > 0 and str(t.get("text", "")).strip()
        ]
        with self._data_lock:
            snapshot = {
                "session": int(session_num),
                "start_time": self.session_start_time,
                "end_time": end_time_str,
                "minutes": int(actual_minutes),
                "goal": str(goal_text or "").strip(),
                "purity_percent": report["purity_percent"],
                "deep_work_seconds": report["deep_work_seconds"],
                "deep_work_str": report["deep_work_str"],
                "online_study_seconds": report["online_study_seconds"],
                "online_study_str": report["online_study_str"],
                "distracted_seconds": report["distracted_seconds"],
                "distracted_str": report["distracted_str"],
                "total_tracked_seconds": report["total_tracked_seconds"],
                "total_tracked_str": report["total_tracked_str"],
                "breakdown": report["breakdown"],
                "tasks_breakdown": cleaned_tasks,
            }
            self.completed_sessions_today.append(snapshot)
            self._reset_session_unlocked()
        self.save_daily_stats()
        return snapshot

    def save_session_reflection(self, session_num, rating, note_text="") -> bool:
        """Persists user reflection rating and note into the matching archived session."""
        updated = False
        try:
            target_num = int(session_num)
        except (TypeError, ValueError):
            return False

        clean_note = str(note_text or "").strip()[:1000]
        try:
            clean_rating = None if rating is None else max(1, min(5, int(rating)))
        except (TypeError, ValueError):
            clean_rating = None

        with self._data_lock:
            for sess in reversed(self.completed_sessions_today):
                if sess.get("session") == target_num:
                    sess["reflection_rating"] = clean_rating
                    sess["reflection_note"] = clean_note
                    updated = True
                    break

        if updated:
            self.save_daily_stats()
        return updated

    def set_youtube_fb_study_mode(self, enabled: bool):
        """Allows YouTube / Facebook to be counted as online study tools."""
        with self._data_lock:
            self.allow_youtube_fb_study = bool(enabled)

    @staticmethod
    def _dual_platform_info(app_key: str, new_category: str):
        dual_prefixes = ("youtube", "facebook", "reddit", "twitter", "x")
        base_plat = None
        for p in dual_prefixes:
            if app_key in (f"{p}_study", f"{p}_ent"):
                base_plat = p
                break
        if base_plat is None:
            return None
        target_is_study = new_category in ("online_study", "deep_work")
        target_key = f"{base_plat}_study" if target_is_study else f"{base_plat}_ent"
        plat_label = (
            "YouTube" if base_plat == "youtube"
            else ("Facebook" if base_plat == "facebook"
                  else base_plat.upper() if base_plat == "x" else base_plat.capitalize())
        )
        target_name = f"{plat_label} • {'Học tập' if target_is_study else 'Giải trí'}"
        target_cat = "online_study" if target_is_study else "entertainment"
        return base_plat, target_key, target_name, target_cat

    @classmethod
    def _reclassify_store(cls, store, app_key: str, new_category: str) -> bool:
        if app_key not in store:
            return False
        dual = cls._dual_platform_info(app_key, new_category)
        if dual is not None:
            _base_plat, target_key, target_name, target_cat = dual
            if target_key == app_key:
                store[app_key]["category"] = new_category
                return True
            old_entry = store.pop(app_key)
            if target_key not in store:
                old_entry["key"] = target_key
                old_entry["name"] = target_name
                old_entry["category"] = target_cat
                old_entry["manual"] = None
                store[target_key] = old_entry
            else:
                store[target_key]["seconds"] = store[target_key].get("seconds", 0) + old_entry.get("seconds", 0)
                if not store[target_key].get("last_title") and old_entry.get("last_title"):
                    store[target_key]["last_title"] = old_entry.get("last_title", "")
            return True

        store[app_key]["category"] = new_category
        store[app_key]["manual"] = new_category
        return True

    @classmethod
    def _transfer_dual_store_seconds(cls, store, app_key: str, new_category: str, moved_seconds: int) -> bool:
        """Transfers moved_seconds of a dual-platform key in store without merging unrelated sessions."""
        if app_key not in store or moved_seconds <= 0:
            return False
        dual = cls._dual_platform_info(app_key, new_category)
        if dual is None:
            return False
        _base_plat, target_key, target_name, target_cat = dual
        if target_key == app_key:
            store[app_key]["category"] = new_category
            return True

        cur_sec = int(store[app_key].get("seconds", 0) or 0)
        if cur_sec <= moved_seconds:
            return cls._reclassify_store(store, app_key, new_category)

        store[app_key]["seconds"] = cur_sec - moved_seconds
        if target_key not in store:
            store[target_key] = {
                "key": target_key,
                "name": target_name,
                "category": target_cat,
                "seconds": moved_seconds,
                "last_title": store[app_key].get("last_title", ""),
                "manual": None,
            }
        else:
            store[target_key]["seconds"] = int(store[target_key].get("seconds", 0) or 0) + moved_seconds
        return True

    def _reclassify_session_breakdown(self, sess: dict, app_key: str, new_category: str):
        """Reclassifies app_key inside a single archived session dict and recalculates totals."""
        breakdown = sess.get("breakdown")
        if not isinstance(breakdown, list):
            return False, 0

        dual = self._dual_platform_info(app_key, new_category)
        changed = False
        moved_sec = 0

        if dual is not None:
            _base_plat, target_key, target_name, target_cat = dual
            src_idx = next((i for i, it in enumerate(breakdown) if it.get("key") == app_key), None)
            if src_idx is not None:
                src_item = breakdown[src_idx]
                moved_sec = int(src_item.get("seconds", 0) or 0)
                if target_key == app_key:
                    src_item["category"] = new_category
                else:
                    dst_item = next((it for it in breakdown if it.get("key") == target_key), None)
                    if dst_item is not None:
                        new_sec = int(dst_item.get("seconds", 0) or 0) + moved_sec
                        dst_item["seconds"] = new_sec
                        m, s = new_sec // 60, new_sec % 60
                        dst_item["time_str"] = f"{m}p {s}s" if m > 0 else f"{s}s"
                        breakdown.pop(src_idx)
                    else:
                        src_item["key"] = target_key
                        src_item["name"] = target_name
                        src_item["category"] = target_cat
                changed = True
        else:
            for item in breakdown:
                if item.get("key") == app_key:
                    item["category"] = new_category
                    moved_sec += int(item.get("seconds", 0) or 0)
                    changed = True

        if not changed:
            return False, 0

        deep_s = 0
        online_s = 0
        dist_s = 0
        for item in breakdown:
            sec = int(item.get("seconds", 0) or 0)
            cat = item.get("category")
            if cat == "deep_work":
                deep_s += sec
            elif cat == "online_study":
                online_s += sec
            else:
                dist_s += sec

        total_recorded = deep_s + online_s + dist_s
        total_s = max(1, total_recorded)
        prod_s = deep_s + online_s
        for item in breakdown:
            item["percent"] = min(100, max(0, int((int(item.get("seconds", 0) or 0) / total_s) * 100)))
        breakdown.sort(key=lambda x: int(x.get("seconds", 0) or 0), reverse=True)

        sess["deep_work_seconds"] = deep_s
        sess["online_study_seconds"] = online_s
        sess["distracted_seconds"] = dist_s
        sess["deep_work_str"] = self._fmt_time(deep_s)
        sess["online_study_str"] = self._fmt_time(online_s)
        sess["distracted_str"] = self._fmt_time(dist_s)
        sess["total_tracked_seconds"] = max(int(sess.get("total_tracked_seconds", 0) or 0), total_recorded)
        sess["total_tracked_str"] = self._fmt_time(sess["total_tracked_seconds"])
        sess["purity_percent"] = (
            max(0, min(100, int((prod_s / total_s) * 100)))
            if total_recorded > 0 else 100
        )
        return True, moved_sec

    def reclassify_item(self, app_key: str, new_category: str, scope: str = "daily", session_num=None):
        """Changes an app's category and keeps daily, current session, and archived sessions in sync."""
        updated = False
        dual = self._dual_platform_info(app_key, new_category)
        with self._data_lock:
            if scope in ("daily", "current"):
                for store in (self.usage_records, self.session_records):
                    if self._reclassify_store(store, app_key, new_category):
                        updated = True
                for sess in self.completed_sessions_today:
                    sess_changed, _ = self._reclassify_session_breakdown(sess, app_key, new_category)
                    if sess_changed:
                        updated = True
            elif scope == "session" and session_num is not None:
                try:
                    target_sess_num = int(session_num)
                except (TypeError, ValueError):
                    target_sess_num = None

                moved_total = 0
                if target_sess_num is not None:
                    for sess in self.completed_sessions_today:
                        if sess.get("session") == target_sess_num:
                            sess_changed, moved_sec = self._reclassify_session_breakdown(
                                sess, app_key, new_category
                            )
                            if sess_changed:
                                updated = True
                                moved_total = moved_sec
                            break

                if dual is not None:
                    if moved_total > 0:
                        if self._transfer_dual_store_seconds(
                            self.usage_records, app_key, new_category, moved_total
                        ):
                            updated = True
                else:
                    for store in (self.usage_records, self.session_records):
                        if self._reclassify_store(store, app_key, new_category):
                            updated = True
                    for sess in self.completed_sessions_today:
                        if target_sess_num is None or sess.get("session") != target_sess_num:
                            sess_changed, _ = self._reclassify_session_breakdown(
                                sess, app_key, new_category
                            )
                            if sess_changed:
                                updated = True
        if updated:
            self.save_daily_stats()

    def _worker_loop(self, stop_event: threading.Event):
        last_mono = time.monotonic()
        accum = 0.0
        while not stop_event.is_set() and self.is_monitoring:
            if stop_event.wait(1.0):
                break
            if not self.is_monitoring:
                break
            now_mono = time.monotonic()
            delta = max(0.0, now_mono - last_mono)
            last_mono = now_mono
            if delta > 5.0:
                delta = 1.0
            accum += delta
            inc = int(accum)
            if inc >= 1:
                accum -= inc
                self._process_active_window(elapsed_seconds=inc)
            if now_mono - self._last_save_mono >= 15.0:
                self._last_save_mono = now_mono
                self.save_daily_stats()

    @staticmethod
    def _extract_clean_title(raw_title: str) -> str:
        t = (raw_title or "").strip()
        lower = t.lower()
        for suf in BROWSER_SUFFIXES:
            if lower.endswith(suf):
                t = t[:len(t) - len(suf)].strip()
                lower = t.lower()
                break
        if lower.endswith(" - youtube"):
            t = t[:-10].strip()
        return t

    @staticmethod
    def _is_youtube_homepage(raw_title: str) -> bool:
        t = (raw_title or "").strip().lower()
        for suf in BROWSER_SUFFIXES:
            if t.endswith(suf):
                t = t[:len(t) - len(suf)].strip()
                break
        return t in ("youtube", "youtube.com", "")

    @staticmethod
    def _has_study_signal_with(title_lower: str, custom_kws) -> bool:
        if any(skw in title_lower for skw in STUDY_KEYWORDS):
            return True
        if any(ckw in title_lower for ckw in custom_kws):
            return True
        return False

    def _has_study_signal(self, title_lower: str) -> bool:
        with self._data_lock:
            custom_kws = list(self.custom_study_keywords)
        return self._has_study_signal_with(title_lower, custom_kws)

    @staticmethod
    def _matches_ent_keyword(kw: str, full_text: str) -> bool:
        if kw in BOUNDARY_ENTERTAINMENT_KEYWORDS:
            return bool(_BOUNDARY_PATTERNS[kw].search(full_text))
        return kw in full_text

    def _classify_window(self, raw_title: str, proc_name: str):
        """
        Classifies active window into ("deep_work", "online_study", "entertainment").
        Returns (app_key, display_name, category, clean_title).
        """
        with self._data_lock:
            custom_kws = list(self.custom_study_keywords)
            allowed_videos = set(self.allowed_video_titles)
            allow_yt_fb = bool(self.allow_youtube_fb_study)
            temp_yt_study = bool(self.session_youtube_study_temp)

        title_lower = (raw_title or "").lower()
        proc_lower = (proc_name or "").lower()
        full_text = f"{title_lower} {proc_lower}"
        clean_title = self._extract_clean_title(raw_title)
        clean_lower = clean_title.lower()
        has_study_kw = self._has_study_signal_with(title_lower, custom_kws)

        # 1. Known desktop productivity/dev/study apps take precedence over title substrings
        if proc_lower in PRODUCTIVITY_PROCS:
            return proc_lower, PRODUCTIVITY_PROCS[proc_lower], "deep_work", clean_title

        is_browser = proc_lower in BROWSER_PROCS
        is_flexible_plat = any(plat in full_text for plat in FLEXIBLE_PLATFORMS)

        # 2. Known dev/study web platforms (when not on dual-use social platforms like YouTube/FB)
        if not is_flexible_plat:
            for bucket_key, bucket_name, bucket_cat, patterns in BROWSER_STUDY_BUCKETS:
                if any(pat in title_lower for pat in patterns):
                    return bucket_key, bucket_name, bucket_cat, clean_title

        # 3. Explicit entertainment check
        for kw in ENTERTAINMENT_KEYWORDS:
            if self._matches_ent_keyword(kw, full_text):
                if kw == "game" and has_study_kw:
                    continue
                display_name = kw.capitalize()
                if kw in ("truyen", "manga", "manhwa", "comic", "webtruyen", "truyenfull", "nettruyen", "truyenqq"):
                    display_name = "Đọc Truyện / Manga"
                elif kw in ("steam", "genshin", "dota", "league of legends", "valorant", "csgo", "roblox", "game"):
                    display_name = "Game / Trò chơi"
                elif kw in ("shopee", "lazada", "tiki"):
                    display_name = "Mua sắm Online"
                elif kw == "shorts":
                    display_name = "YouTube Shorts" if "youtube" in full_text else "Video ngắn"
                elif kw == "tiktok":
                    display_name = "TikTok"
                return kw, display_name, "entertainment", clean_title

        # 4. Flexible dual-use platforms (split into distinct _study vs _ent keys)
        for plat in FLEXIBLE_PLATFORMS:
            if plat in full_text:
                plat_name = (
                    "YouTube" if "youtube" in plat
                    else ("Facebook" if "facebook" in plat or "fb.com" in plat else plat.capitalize())
                )
                plat_id = "facebook" if plat == "fb.com" else ("x" if plat == "x.com" else plat)
                is_video_approved = bool(clean_lower and clean_lower in allowed_videos)
                is_study = allow_yt_fb or temp_yt_study or has_study_kw or is_video_approved

                if is_study:
                    return f"{plat_id}_study", f"{plat_name} • Học tập", "online_study", clean_title
                return f"{plat_id}_ent", f"{plat_name} • Giải trí", "entertainment", clean_title

        # 5. Browsers: split into site-level buckets for richer Purity Report
        if is_browser:
            if any(p in title_lower for p in ("google search", "tìm trên google")) or title_lower.endswith(" - google"):
                return "site_google_search", "Google Search", "online_study", clean_title
            if has_study_kw:
                return "browser_study", "Tài liệu học Online", "online_study", clean_title
            dom_match = _DOMAIN_RE.search(clean_lower)
            if dom_match:
                dom = dom_match.group(1)
                return f"site_{dom}", dom, "deep_work", clean_title
            short_name = clean_title[:28] if clean_title else "Trình duyệt Web"
            return "browser_general", short_name, "deep_work", clean_title

        # 6. Local Desktop Apps
        app_name = proc_lower.replace(".exe", "").capitalize()
        if "code" in proc_lower or "devenv" in proc_lower:
            app_name = "VS Code / IDE"
        elif "word" in proc_lower or "winword" in proc_lower:
            app_name = "Microsoft Word"
        elif "excel" in proc_lower:
            app_name = "Microsoft Excel"
        elif "powerpnt" in proc_lower:
            app_name = "PowerPoint"
        elif "acrobat" in proc_lower or "foxit" in proc_lower or "sumatra" in proc_lower:
            app_name = "Đọc tài liệu PDF"
        elif "notepad" in proc_lower:
            app_name = "Notepad"

        return proc_lower, app_name, "deep_work", clean_title

    @staticmethod
    def _record_tick(store, app_key, display_name, category, raw_title, seconds=1):
        if app_key not in store:
            store[app_key] = {
                "key": app_key,
                "name": display_name,
                "category": category,
                "seconds": 0,
                "last_title": raw_title[:80],
                "manual": None,
            }
        store[app_key]["seconds"] += max(1, int(seconds))
        store[app_key]["name"] = display_name
        store[app_key]["last_title"] = raw_title[:80]

    def _process_active_window(self, elapsed_seconds=1):
        try:
            inc = max(1, int(elapsed_seconds))
            raw_title, proc_name, hwnd = get_active_window_info()
            if not hwnd or not proc_name:
                return

            app_key, display_name, category, clean_title = self._classify_window(raw_title, proc_name)
            is_yt_home = ("youtube" in raw_title.lower()) and self._is_youtube_homepage(raw_title)

            trigger_barrier = False
            title_snippet = clean_title[:55] if clean_title else (raw_title[:50] or display_name)

            with self._data_lock:
                self.total_tracked_seconds += inc
                self.session_total_seconds += inc
                self.last_active_hwnd = hwnd
                self.last_active_proc = proc_name
                self.last_active_key = app_key
                self.last_active_category = category
                self.last_active_title = clean_title or raw_title

                # Respect explicit manual override per key
                if app_key in self.usage_records and self.usage_records[app_key].get("manual"):
                    category = self.usage_records[app_key]["manual"]

                self._record_tick(
                    self.usage_records, app_key, display_name, category, clean_title or raw_title, seconds=inc
                )
                self._record_tick(
                    self.session_records, app_key, display_name, category, clean_title or raw_title, seconds=inc
                )
                self._session_tick_log.append((app_key, inc))

                now = time.monotonic()
                expired_hwnds = [h for h, exp in list(self.snoozed_hwnds.items()) if now >= exp]
                for h in expired_hwnds:
                    del self.snoozed_hwnds[h]

                if is_yt_home:
                    if self._yt_homepage_since is None:
                        self._yt_homepage_since = now
                else:
                    self._yt_homepage_since = None

                is_snoozed = hwnd in self.snoozed_hwnds
                is_distracted = category == "entertainment"

                if is_distracted and (hwnd not in self.allowed_hwnds) and not is_snoozed:
                    # 12s homepage search grace period so user can type and open a lecture video
                    if is_yt_home and self._yt_homepage_since is not None and (now - self._yt_homepage_since < 12.0):
                        self.in_distraction = False
                        self._distraction_grace_since = None
                        self._barrier_triggered_for_streak = False
                    else:
                        self.current_distracted_hwnd = hwnd
                        self.last_distracted_key = app_key
                        self.last_distracted_title = clean_title or raw_title
                        if not self.in_distraction:
                            self.in_distraction = True
                            self._distraction_grace_since = now
                            self._barrier_triggered_for_streak = False
                            now_str = time.strftime("%H:%M:%S")
                            event = {
                                "app": display_name,
                                "title": title_snippet,
                                "time": now_str,
                                "duration": inc,
                            }
                            self.distraction_events.append(dict(event))
                            self.session_events.append(dict(event))
                        else:
                            if self.distraction_events:
                                self.distraction_events[-1]["duration"] += inc
                            if self.session_events:
                                self.session_events[-1]["duration"] += inc

                        grace_elapsed = now - (self._distraction_grace_since if self._distraction_grace_since is not None else now)
                        cooldown_ok = (self.last_distraction_time < 0) or (now - self.last_distraction_time > 8.0)
                        if (
                            self.barrier_enabled
                            and not self._barrier_triggered_for_streak
                            and grace_elapsed >= self.barrier_grace_seconds
                            and cooldown_ok
                        ):
                            self._barrier_triggered_for_streak = True
                            self.last_distraction_time = now
                            trigger_barrier = True
                else:
                    self.in_distraction = False
                    self._distraction_grace_since = None
                    self._barrier_triggered_for_streak = False

            if trigger_barrier and self.on_barrier_trigger:
                self.on_barrier_trigger(title_snippet, hwnd)

        except Exception as exc:
            _logger.debug("_process_active_window error: %s", exc)

    @staticmethod
    def _fmt_time(sec):
        mins = sec // 60
        rem_s = sec % 60
        if mins > 0 and rem_s > 0:
            return f"{mins} phút {rem_s} giây"
        elif mins > 0:
            return f"{mins} phút"
        return f"{rem_s} giây"

    def _build_purity_report(self, records_snapshot, tracked_snapshot, events_snapshot, fallback_logged_sec=0):
        sum_usage = sum(d.get("seconds", 0) for _, d in records_snapshot)
        actual_tracked = max(1, max(tracked_snapshot, sum_usage))

        deep_work_sec = 0
        online_study_sec = 0
        entertainment_sec = 0

        breakdown = []
        for key, data in sorted(records_snapshot, key=lambda x: x[1]["seconds"], reverse=True):
            sec = data["seconds"]
            cat = data["category"]
            if cat == "deep_work":
                deep_work_sec += sec
            elif cat == "online_study":
                online_study_sec += sec
            else:
                entertainment_sec += sec

            m = sec // 60
            s = sec % 60
            time_str = f"{m}p {s}s" if m > 0 else f"{s}s"

            breakdown.append({
                "key": key,
                "name": data["name"],
                "category": cat,
                "seconds": sec,
                "time_str": time_str,
                "percent": 0,
                "title": data.get("last_title", ""),
            })

        if fallback_logged_sec > 0 and (deep_work_sec + online_study_sec) < fallback_logged_sec:
            diff = fallback_logged_sec - (deep_work_sec + online_study_sec)
            deep_work_sec += diff
            actual_tracked += diff
            found_study = False
            for b in breakdown:
                if b["category"] == "deep_work":
                    b["seconds"] += diff
                    m = b["seconds"] // 60
                    s = b["seconds"] % 60
                    b["time_str"] = f"{m}p {s}s" if m > 0 else f"{s}s"
                    found_study = True
                    break
            if not found_study:
                m = deep_work_sec // 60
                s = deep_work_sec % 60
                breakdown.insert(0, {
                    "key": "focus_flow_study",
                    "name": "Focus Flow • Học Tập",
                    "category": "deep_work",
                    "seconds": deep_work_sec,
                    "time_str": f"{m}p {s}s" if m > 0 else f"{s}s",
                    "percent": 100,
                    "title": "Thời gian các ca học đã hoàn thành",
                })

        for b in breakdown:
            b["percent"] = min(100, max(0, int((b["seconds"] / max(1, actual_tracked)) * 100)))

        productive_sec = deep_work_sec + online_study_sec
        total_recorded = deep_work_sec + online_study_sec + entertainment_sec
        purity_percent = (
            max(0, min(100, int((productive_sec / total_recorded) * 100)))
            if total_recorded > 0 else 100
        )

        return {
            "purity_percent": purity_percent,
            "deep_work_seconds": deep_work_sec,
            "deep_work_str": self._fmt_time(deep_work_sec),
            "online_study_seconds": online_study_sec,
            "online_study_str": self._fmt_time(online_study_sec),
            "distracted_seconds": entertainment_sec,
            "distracted_str": self._fmt_time(entertainment_sec),
            "productive_str": self._fmt_time(productive_sec),
            "pure_str": self._fmt_time(productive_sec),
            "total_tracked_seconds": actual_tracked,
            "total_tracked_str": self._fmt_time(actual_tracked),
            "incident_count": len(events_snapshot),
            "allow_youtube_fb_study": self.is_youtube_fb_study_enabled(),
            "breakdown": breakdown,
            "events": events_snapshot,
        }

    def get_session_purity_stats(self, total_focus_minutes=50):
        """Returns purity report for ONLY the active/current session."""
        with self._data_lock:
            records_snapshot = [(k, dict(v)) for k, v in self.session_records.items()]
            tracked_snapshot = self.session_total_seconds
            events_snapshot = [dict(e) for e in self.session_events]
        return self._build_purity_report(records_snapshot, tracked_snapshot, events_snapshot, fallback_logged_sec=0)

    def get_purity_stats(self, total_focus_minutes=50):
        """Returns accumulated daily purity report."""
        with self._data_lock:
            records_snapshot = [(k, dict(v)) for k, v in self.usage_records.items()]
            tracked_snapshot = self.total_tracked_seconds
            events_snapshot = [dict(e) for e in self.distraction_events]
            today_key = self.current_date or time.strftime("%Y-%m-%d")

        today_logged_sec = 0
        try:
            cfg = load_config()
            today_entry = (cfg.get("daily_history") or {}).get(today_key, {})
            today_logged_mins = int((today_entry or {}).get("minutes", 0) or 0)
            if today_logged_mins > 0:
                today_logged_sec = today_logged_mins * 60
        except Exception as exc:
            _logger.debug("get_purity_stats failed reading daily_history: %s", exc)

        return self._build_purity_report(
            records_snapshot, tracked_snapshot, events_snapshot, fallback_logged_sec=today_logged_sec
        )

    def get_analytics_bundle(self, session_num=1, is_focus_active=False, total_focus_minutes=50, current_tasks_breakdown=None):
        """Returns current session report, archived sessions list, and daily summary for Tab 3."""
        current_tasks = [
            {
                "text": str(t.get("text", "")).strip(),
                "seconds": max(0, int(t.get("seconds", 0) or 0)),
                "done": bool(t.get("done", False)),
            }
            for t in (current_tasks_breakdown or [])
            if isinstance(t, dict) and int(t.get("seconds", 0) or 0) > 0 and str(t.get("text", "")).strip()
        ]
        current_report = self.get_session_purity_stats(total_focus_minutes)
        with self._data_lock:
            current_report["session"] = int(session_num)
            current_report["start_time"] = self.session_start_time
            current_report["is_active"] = bool(is_focus_active)
            current_report["tasks_breakdown"] = current_tasks
            sessions_copy = [dict(s) for s in self.completed_sessions_today]

        daily_report = self.get_purity_stats(total_focus_minutes)

        daily_goal_map = {}
        for sess in sessions_copy:
            for t in sess.get("tasks_breakdown", []):
                txt = str(t.get("text", "")).strip()
                sec = max(0, int(t.get("seconds", 0) or 0))
                if txt and sec > 0:
                    entry = daily_goal_map.setdefault(txt, {"text": txt, "seconds": 0, "done": False})
                    entry["seconds"] += sec
                    if t.get("done"):
                        entry["done"] = True
        for t in current_tasks:
            txt = t["text"]
            entry = daily_goal_map.setdefault(txt, {"text": txt, "seconds": 0, "done": False})
            entry["seconds"] += t["seconds"]
            entry["done"] = bool(t.get("done"))

        daily_report["tasks_breakdown"] = sorted(
            daily_goal_map.values(), key=lambda x: x["seconds"], reverse=True
        )

        return {
            "current_session": current_report,
            "sessions": sessions_copy,
            "daily": daily_report,
        }

    @staticmethod
    def _is_display_playback_active() -> bool:
        """Returns True if Windows reports ES_DISPLAY_REQUIRED (video/meeting playback)."""
        if powrprof is None:
            return False
        try:
            state = ctypes.c_ulong(0)
            res = powrprof.CallNtPowerInformation(16, None, 0, ctypes.byref(state), ctypes.sizeof(state))
            return res == 0 and bool(state.value & 0x00000002)
        except Exception as exc:
            _logger.debug("_is_display_playback_active error: %s", exc)
            return False

    @staticmethod
    def _is_window_fullscreen(hwnd) -> bool:
        """Returns True if hwnd covers its monitor bounds (e.g. fullscreen lecture/slides)."""
        if not hwnd:
            return False
        try:
            import win32api
            import win32gui

            rect = win32gui.GetWindowRect(hwnd)
            mon = win32api.MonitorFromWindow(hwnd, 2)
            if not mon:
                return False
            mrect = win32api.GetMonitorInfo(mon).get("Monitor")
            if not mrect:
                return False
            return (
                rect[0] <= mrect[0] + 4
                and rect[1] <= mrect[1] + 4
                and rect[2] >= mrect[2] - 4
                and rect[3] >= mrect[3] - 4
                and (rect[2] - rect[0]) >= 800
            )
        except Exception as exc:
            _logger.debug("_is_window_fullscreen error: %s", exc)
            return False

    def is_passive_media_active(self) -> bool:
        """Returns True when user appears to be watching a lecture, online class, or fullscreen study media."""
        with self._data_lock:
            hwnd = self.last_active_hwnd
            proc = (self.last_active_proc or "").lower()
            key = (self.last_active_key or "").lower()
            cat = (self.last_active_category or "").lower()
            title = (self.last_active_title or "").lower()

        if cat == "entertainment":
            return False
        if key == "youtube_study":
            return True

        passive_hints = (
            "meet", "zoom", "teams", "classroom", "coursera", "udemy", "edx",
            "bkel", "lms", "canvas", "drive.google", "vimeo", "bilibili",
            "vlc", "mpv", "potplayer", "mpc-hc", "media player",
            "bài giảng", "bai giang", "lecture", "livestream",
        )
        combined = f"{key} {title} {proc}"
        if any(h in combined for h in passive_hints):
            return True

        is_own_app = ("focus flow" in title) or ("focus flow" in proc)
        if not is_own_app and cat in ("deep_work", "online_study"):
            if self._is_window_fullscreen(hwnd) or self._is_display_playback_active():
                return True
        return False

    def adjust_idle_seconds(self, ded_seconds: int):
        """Subtracts false AFK seconds safely across recent records instead of dumping into one key."""
        rem = max(0, int(ded_seconds or 0))
        if rem <= 0:
            return
        with self._data_lock:
            self.session_total_seconds = max(0, self.session_total_seconds - rem)
            self.total_tracked_seconds = max(0, self.total_tracked_seconds - rem)

            deduct_map = {}
            leftover = rem

            # 1. Walk backward through recent tick log first
            while leftover > 0 and self._session_tick_log:
                key, sec = self._session_tick_log.pop()
                take = min(leftover, sec)
                deduct_map[key] = deduct_map.get(key, 0) + take
                leftover -= take
                if sec > take:
                    self._session_tick_log.append((key, sec - take))

            for key, take in deduct_map.items():
                for store in (self.session_records, self.usage_records):
                    if key in store:
                        store[key]["seconds"] = max(0, int(store[key].get("seconds", 0)) - take)

            # 2. If leftover remains (e.g. tick log shorter than AFK gap), distribute across records safely
            if leftover > 0:
                candidate_keys = []
                if self.last_active_key:
                    candidate_keys.append(self.last_active_key)
                other_keys = [
                    k for k, _ in sorted(
                        self.session_records.items(),
                        key=lambda kv: kv[1].get("seconds", 0),
                        reverse=True,
                    )
                    if k != self.last_active_key
                ]
                candidate_keys.extend(other_keys)

                for key in candidate_keys:
                    if leftover <= 0:
                        break
                    sess_avail = int(self.session_records.get(key, {}).get("seconds", 0))
                    usage_avail = int(self.usage_records.get(key, {}).get("seconds", 0))
                    max_take = max(sess_avail, usage_avail)
                    if max_take <= 0:
                        continue
                    take = min(leftover, max_take)
                    for store in (self.session_records, self.usage_records):
                        if key in store:
                            store[key]["seconds"] = max(0, int(store[key].get("seconds", 0)) - take)
                    leftover -= take

        self.save_daily_stats()

    def get_date_report(self, date_key: str):
        """Returns daily purity & goal breakdown for any saved date YYYY-MM-DD."""
        key = str(date_key or "").strip()
        if not key or key == (self.current_date or time.strftime("%Y-%m-%d")):
            bundle = self.get_analytics_bundle()
            daily = dict(bundle["daily"])
            daily["date"] = key or self.current_date
            daily["sessions_count"] = len(bundle["sessions"])
            daily["sessions"] = bundle["sessions"]
            daily["is_today"] = True
            return daily

        try:
            cfg = load_config()
            usage = (cfg.get("daily_usage") or {}).get(key, {}) or {}
            hist = (cfg.get("daily_history") or {}).get(key, {}) or {}
        except Exception as exc:
            _logger.debug("get_date_report failed loading %s: %s", key, exc)
            usage = {}
            hist = {}

        raw_records = dict(usage.get("records", {}) or {})
        records = self._migrate_legacy_records(raw_records)
        tracked = int(usage.get("total_seconds", sum(r.get("seconds", 0) for r in records.values())) or 0)
        events = list(usage.get("events", []) or [])
        sessions_detail = list(usage.get("sessions_detail", []) or [])
        hist_mins = int(hist.get("minutes", 0) or 0)
        report = self._build_purity_report(
            list(records.items()), tracked, events, fallback_logged_sec=hist_mins * 60
        )

        goal_map = {}
        for sess in sessions_detail:
            for t in sess.get("tasks_breakdown", []):
                txt = str(t.get("text", "")).strip()
                sec = max(0, int(t.get("seconds", 0) or 0))
                if txt and sec > 0:
                    entry = goal_map.setdefault(txt, {"text": txt, "seconds": 0, "done": False})
                    entry["seconds"] += sec
                    if t.get("done"):
                        entry["done"] = True

        report["tasks_breakdown"] = sorted(
            goal_map.values(), key=lambda x: x["seconds"], reverse=True
        )
        report["date"] = key
        report["sessions_count"] = len(sessions_detail) if sessions_detail else int(hist.get("sessions", 0) or 0)
        report["sessions"] = sessions_detail
        report["is_today"] = False
        return report
