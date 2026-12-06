import os
import sys

# Triple-layer defense against Windows Mark-of-the-Web (Zone.Identifier)
if getattr(sys, 'frozen', False):
    exe_dir = os.path.dirname(sys.executable)
    internal_dir = os.path.join(exe_dir, '_internal')
    if os.path.exists(internal_dir):
        if hasattr(os, 'add_dll_directory'):
            try:
                os.add_dll_directory(internal_dir)
                os.add_dll_directory(exe_dir)
            except Exception:
                pass
        os.environ['PATH'] = f"{internal_dir};{exe_dir};" + os.environ.get('PATH', '')

        # Automatically unblock all DLLs (strip Zone.Identifier alternate data streams)
        try:
            for root, _, files in os.walk(internal_dir):
                for f in files:
                    if f.lower().endswith(('.dll', '.exe', '.json')):
                        p = os.path.join(root, f)
                        zone_stream = p + ':Zone.Identifier'
                        if os.path.exists(zone_stream):
                            try:
                                os.remove(zone_stream)
                            except Exception:
                                pass
        except Exception:
            pass

import copy
import time
import json
import ctypes
from ctypes import wintypes
import threading
import urllib.request
import webbrowser
import tempfile
import shutil
import zipfile
import subprocess
import webview

# Ensure src/ directory is in python search path
SRC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src')
if os.path.exists(SRC_DIR) and SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from logger import get_logger
from config_manager import (
    get_resource_dir,
    get_data_dir,
    load_config,
    save_config,
    update_config,
)
from sound_manager import (
    set_sound_enabled,
    set_sound_volume,
    play_break_sound,
    play_focus_sound,
    ensure_sounds,
)
from system_actions import (
    turn_off_monitor,
    wake_up_monitor,
    lock_workstation,
    set_windows_startup,
    is_windows_startup_enabled,
)
from distraction_monitor import DistractionMonitor
from productivity_toolkit import MicroChecklist, BrainDumpManager

logger = get_logger("focus_flow.main")

IDLE_THRESHOLD_SECONDS = 600   # 10 minutes without mouse/keyboard input
LOCK_IDLE_SECONDS = 15         # Fast pause after 15s on Windows Lock Screen (Win+L)

STATE_IDLE = "IDLE"
STATE_FOCUS = "FOCUS"
STATE_BREAK = "BREAK"
STATE_PAUSED = "PAUSED"

APP_TITLE = "Focus Flow • Pomodoro 50/10 Pro"
APP_VERSION = "2.3.2"
GITHUB_REPO = "baro-hcmut/focus_flow"
SINGLE_INSTANCE_MUTEX_NAME = "Local\\FocusFlow_SingleInstance_Mutex"
ERROR_ALREADY_EXISTS = 183

# Resolve icon path from resource directory
_RESOURCE_DIR = get_resource_dir()
APP_ICON_PATH = os.path.join(_RESOURCE_DIR, 'assets', 'focus_flow_v2.ico')
if not os.path.exists(APP_ICON_PATH):
    APP_ICON_PATH = os.path.join(_RESOURCE_DIR, 'assets', 'app_icon.ico')
if not os.path.exists(APP_ICON_PATH):
    APP_ICON_PATH = os.path.join(_RESOURCE_DIR, 'app_icon.ico')


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("dwTime", ctypes.c_uint32),
    ]


# Win32 DLLs and explicit 64-bit safe ctypes signatures (F-10)
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

user32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
user32.OpenInputDesktop.restype = wintypes.HANDLE

user32.CloseDesktop.argtypes = [wintypes.HANDLE]
user32.CloseDesktop.restype = wintypes.BOOL

user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
user32.GetLastInputInfo.restype = wintypes.BOOL

kernel32.QueryUnbiasedInterruptTime.argtypes = [ctypes.POINTER(ctypes.c_uint64)]
kernel32.QueryUnbiasedInterruptTime.restype = wintypes.BOOL

kernel32.GetTickCount64.argtypes = []
kernel32.GetTickCount64.restype = ctypes.c_uint64

user32.LoadImageW.argtypes = [
    wintypes.HINSTANCE,
    wintypes.LPCWSTR,
    wintypes.UINT,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
user32.LoadImageW.restype = wintypes.HANDLE

user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendMessageW.restype = wintypes.LPARAM

user32.DestroyIcon.argtypes = [wintypes.HICON]
user32.DestroyIcon.restype = wintypes.BOOL

user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL

user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL

user32.GetMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG),
    wintypes.HWND,
    wintypes.UINT,
    wintypes.UINT,
]
user32.GetMessageW.restype = wintypes.BOOL

user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostThreadMessageW.restype = wintypes.BOOL

user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND

user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD

user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
user32.SetWindowPos.restype = wintypes.BOOL

user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL

user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL

user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL

user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND

kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE

kernel32.GetLastError.argtypes = []
kernel32.GetLastError.restype = wintypes.DWORD

kernel32.ReleaseMutex.argtypes = [wintypes.HANDLE]
kernel32.ReleaseMutex.restype = wintypes.BOOL

kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = wintypes.DWORD

shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [wintypes.LPCWSTR]
shell32.SetCurrentProcessExplicitAppUserModelID.restype = ctypes.HRESULT

shell32.SHGetFolderPathW.argtypes = [
    wintypes.HWND,
    ctypes.c_int,
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
]
shell32.SHGetFolderPathW.restype = ctypes.HRESULT

shell32.SHChangeNotify.argtypes = [ctypes.c_long, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p]
shell32.SHChangeNotify.restype = None

try:
    from System import Action as DotNetAction
except Exception as e:
    logger.debug("System.Action import failed: %s", e)
    DotNetAction = None

try:
    import clr
    clr.AddReference('System.Windows.Forms')
    clr.AddReference('System.Drawing')
    import System.Windows.Forms as WinForms
    import System.Drawing as Drawing
except Exception as e:
    logger.debug("WinForms/Drawing clr import deferred or unavailable: %s", e)
    WinForms = None
    Drawing = None

try:
    shell32.SetCurrentProcessExplicitAppUserModelID("Antigravity.FocusFlow.Pomodoro.Pro")
except Exception as e:
    logger.debug("SetCurrentProcessExplicitAppUserModelID failed: %s", e)

# Idle tracking baseline for QueryUnbiasedInterruptTime (excludes Sleep/Hibernate)
_idle_track_lock = threading.Lock()
_last_input_dw_time = None
_last_input_unbiased_sec = 0.0

# App icon handle tracking (F-33)
_icon_lock = threading.Lock()
_current_hicon = None

# Single-instance mutex handle tracking (F-04)
_mutex_lock = threading.Lock()
_single_instance_mutex = None


def _get_unbiased_seconds() -> float:
    """Returns Windows unbiased interrupt time in seconds (excludes Sleep/Hibernate)."""
    q = ctypes.c_uint64(0)
    if kernel32.QueryUnbiasedInterruptTime(ctypes.byref(q)):
        return q.value / 10_000_000.0
    return 0.0


def get_windows_idle_seconds() -> int:
    """
    Returns unbiased seconds since last mouse or keyboard input on Windows.
    Combines GetLastInputInfo with QueryUnbiasedInterruptTime (100ns units) so
    Windows Sleep/Hibernate time is NOT counted as AFK idle time (F-09).
    """
    global _last_input_dw_time, _last_input_unbiased_sec
    try:
        lii = LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if not user32.GetLastInputInfo(ctypes.byref(lii)):
            return 0

        now_unbiased = _get_unbiased_seconds()
        if now_unbiased <= 0.0:
            now_tick_ms = kernel32.GetTickCount64() & 0xFFFFFFFF
            elapsed_ms = (now_tick_ms - (lii.dwTime & 0xFFFFFFFF)) & 0xFFFFFFFF
            return max(0, int(elapsed_ms // 1000))

        now_tick_ms = kernel32.GetTickCount64() & 0xFFFFFFFF
        tick_idle_sec = ((now_tick_ms - (lii.dwTime & 0xFFFFFFFF)) & 0xFFFFFFFF) / 1000.0

        with _idle_track_lock:
            dw = int(lii.dwTime)
            if _last_input_dw_time is None:
                _last_input_dw_time = dw
                offset = tick_idle_sec if tick_idle_sec < IDLE_THRESHOLD_SECONDS else 0.0
                _last_input_unbiased_sec = max(0.0, now_unbiased - offset)
            elif _last_input_dw_time != dw:
                _last_input_dw_time = dw
                offset = tick_idle_sec if tick_idle_sec < 10.0 else 0.0
                _last_input_unbiased_sec = max(0.0, now_unbiased - offset)

            idle_sec = now_unbiased - _last_input_unbiased_sec
            return max(0, int(idle_sec))
    except Exception as e:
        logger.debug("get_windows_idle_seconds failed: %s", e)
    return 0


def is_windows_desktop_locked() -> bool:
    """Returns True when Windows workstation is locked (Win+L / secure desktop)."""
    try:
        hdesk = user32.OpenInputDesktop(0, False, 0x0001)
        if hdesk:
            user32.CloseDesktop(hdesk)
            return False
        return True
    except Exception as e:
        logger.debug("is_windows_desktop_locked failed: %s", e)
        return False


def parse_version_tuple(v_str):
    """Parses a version string like 'v1.0' or '1.0.0' into an integer tuple (1, 0, 0)."""
    cleaned = str(v_str).lower().lstrip('v')
    parts = []
    for p in cleaned.split('.'):
        digits = ''.join(c for c in p if c.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def check_github_update():
    """Queries GitHub Releases API for the latest release and compares with current version."""
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(url, headers={
        "User-Agent": f"FocusFlow-App/{APP_VERSION}",
        "Accept": "application/vnd.github+json"
    })
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            latest_tag = data.get("tag_name", "").strip()
            cur_tuple = parse_version_tuple(APP_VERSION)
            latest_tuple = parse_version_tuple(latest_tag)

            has_update = latest_tuple > cur_tuple

            download_url = ""
            for asset in data.get("assets", []):
                if str(asset.get("name", "")).lower().endswith(".zip"):
                    download_url = asset.get("browser_download_url", "") or ""
                    break

            return {
                "has_update": has_update,
                "current_version": f"v{APP_VERSION.lstrip('v')}",
                "latest_version": latest_tag,
                "release_name": data.get("name", latest_tag),
                "release_notes": data.get("body", ""),
                "release_url": data.get("html_url", ""),
                "download_url": download_url,
                "published_at": data.get("published_at", "")
            }
    except Exception as e:
        logger.debug("check_github_update failed: %s", e)
        return {
            "has_update": False,
            "error": str(e),
            "current_version": f"v{APP_VERSION.lstrip('v')}"
        }


def apply_app_icon(hwnd):
    """Sets the custom high-res icon to the Win32 window and destroys any previous HICON."""
    global _current_hicon
    try:
        if not hwnd:
            return
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x00000010
        LR_DEFAULTSIZE = 0x00000040
        WM_SETICON = 0x0080
        if os.path.exists(APP_ICON_PATH):
            hicon = user32.LoadImageW(
                None, APP_ICON_PATH, IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE
            )
            if hicon:
                user32.SendMessageW(hwnd, WM_SETICON, 0, hicon)  # ICON_SMALL
                user32.SendMessageW(hwnd, WM_SETICON, 1, hicon)  # ICON_BIG
                with _icon_lock:
                    old_hicon = _current_hicon
                    _current_hicon = hicon
                if old_hicon and old_hicon != hicon:
                    user32.DestroyIcon(old_hicon)
    except Exception as e:
        logger.debug("apply_app_icon failed: %s", e)


def destroy_app_icon():
    """Destroys the tracked Win32 HICON during shutdown."""
    global _current_hicon
    with _icon_lock:
        hicon = _current_hicon
        _current_hicon = None
    if hicon:
        try:
            user32.DestroyIcon(hicon)
        except Exception as e:
            logger.debug("DestroyIcon failed: %s", e)


def manage_single_instance():
    """
    Enforces single instance via a Windows Named Mutex.
    If already running, restores & focuses the existing window and exits cleanly.
    """
    global _single_instance_mutex
    with _mutex_lock:
        if _single_instance_mutex:
            return
        handle = kernel32.CreateMutexW(None, True, SINGLE_INSTANCE_MUTEX_NAME)
        last_err = ctypes.get_last_error() or kernel32.GetLastError()
        if not handle:
            logger.warning("CreateMutexW failed with error=%s", last_err)
            return

        if last_err == ERROR_ALREADY_EXISTS:
            try:
                hwnd = user32.FindWindowW(None, APP_TITLE)
                if hwnd:
                    if user32.IsIconic(hwnd):
                        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                    else:
                        user32.ShowWindow(hwnd, 5)  # SW_SHOW
                    user32.SetForegroundWindow(hwnd)
            except Exception as e:
                logger.debug("Focusing existing Focus Flow window failed: %s", e)
            try:
                kernel32.ReleaseMutex(handle)
            except Exception as e:
                logger.debug("ReleaseMutex failed in manage_single_instance: %s", e)
            try:
                kernel32.CloseHandle(handle)
            except Exception as e:
                logger.debug("CloseHandle failed in manage_single_instance: %s", e)
            sys.exit(0)

        _single_instance_mutex = handle


def release_single_instance():
    """Releases and closes the single-instance mutex handle on shutdown."""
    global _single_instance_mutex
    with _mutex_lock:
        handle = _single_instance_mutex
        _single_instance_mutex = None
    if handle:
        try:
            kernel32.ReleaseMutex(handle)
        except Exception as e:
            logger.debug("ReleaseMutex failed: %s", e)
        try:
            kernel32.CloseHandle(handle)
        except Exception as e:
            logger.debug("CloseHandle(mutex) failed: %s", e)


def ensure_desktop_shortcut():
    """Creates a Desktop shortcut when running as a frozen standalone executable."""
    if not getattr(sys, 'frozen', False):
        return
    try:
        exe_path = sys.executable
        exe_dir = os.path.dirname(exe_path)
        icon_candidates = [
            os.path.join(exe_dir, 'app_icon.ico'),
            os.path.join(exe_dir, '_internal', 'assets', 'focus_flow_v2.ico'),
            os.path.join(exe_dir, 'assets', 'focus_flow_v2.ico'),
            APP_ICON_PATH,
            exe_path,
        ]
        icon_path = next((p for p in icon_candidates if p and os.path.exists(p)), exe_path)

        import win32com.client
        wscript = win32com.client.Dispatch("WScript.Shell")
        user_profile = os.environ.get("USERPROFILE", "")
        desktop_dirs = [
            wscript.SpecialFolders("Desktop"),
            os.path.join(user_profile, "Desktop"),
            os.path.join(user_profile, "OneDrive", "Desktop"),
        ]
        try:
            buf = ctypes.create_unicode_buffer(260)
            shell32.SHGetFolderPathW(None, 0, None, 0, buf)
            if buf.value:
                desktop_dirs.insert(0, buf.value)
        except Exception as e:
            logger.debug("SHGetFolderPathW failed: %s", e)

        for d in set(desktop_dirs):
            if d and os.path.exists(d):
                lnk_path = os.path.join(d, "Focus Flow.lnk")
                sc = wscript.CreateShortcut(lnk_path)
                sc.TargetPath = exe_path
                sc.WorkingDirectory = exe_dir
                sc.IconLocation = f"{icon_path},0"
                sc.Description = APP_TITLE
                sc.Save()
                try:
                    shell32.SHChangeNotify(0x08000000, 0x1000, None, None)
                except Exception as e:
                    logger.debug("SHChangeNotify failed: %s", e)
    except Exception as e:
        logger.debug("ensure_desktop_shortcut failed: %s", e)


class PomodoroApp:
    def __init__(self):
        ensure_desktop_shortcut()
        ensure_sounds()

        # Load configurations
        self.config = load_config()
        set_sound_enabled(bool(self.config.get("sound_enabled", True)))
        set_sound_volume(self.config.get("sound_volume", 80))

        self.focus_duration = max(1, int(self.config.get("focus_minutes", 50) or 50)) * 60
        self.break_duration = max(1, int(self.config.get("break_minutes", 10) or 10)) * 60
        self.eyecare_focus_duration = max(1, int(self.config.get("eyecare_focus_minutes", 50) or 50)) * 60
        self.eyecare_break_duration = max(1, int(self.config.get("eyecare_break_minutes", 10) or 10)) * 60
        self.movie_duration = 30 * 60
        self._pre_movie_mode = "study"
        self._eyecare_accumulated_sec = 0
        self._eyecare_last_total_sec = 0
        self.target_sessions_val = int(self.config.get("target_sessions", 3) or 3)
        self.enforcement_mode = self.config.get("enforcement_mode", "overlay")
        if self.enforcement_mode == "turnoff":
            self.enforcement_mode = "screen_off"

        # State Variables
        self._state_lock = threading.RLock()
        self.state = STATE_IDLE
        self.prev_state = STATE_IDLE
        self.remaining_seconds = self.focus_duration
        self.total_target_seconds = self.focus_duration
        self._phase_rem_float = float(self.focus_duration)
        self._last_mono = time.monotonic()
        self._last_wall = time.time()

        # Load today's history safely
        today_key = time.strftime("%Y-%m-%d")
        self.current_date = today_key
        history = self.config.get("daily_history")
        if not isinstance(history, dict):
            history = {}
        today_data = history.get(today_key)
        if not isinstance(today_data, dict):
            today_data = {}
        self.completed_today = int(today_data.get("sessions", 0) or 0)
        self.total_focus_min = int(today_data.get("minutes", 0) or 0)
        self.current_session = self.completed_today + 1
        self._last_finished_session_num = self.current_session

        self.is_running = True
        self._closing = False
        self._force_quit = False
        self.is_mini_mode = False
        self._mini_mode_lock = threading.Lock()
        self._last_mini_toggle_ts = 0.0
        self._reflection_pending = False
        self.is_fullscreen_overlay = False
        self.current_distracted_hwnd = None
        self.app_mode = "study"  # "study", "eyecare", or "movie"
        self._idle_pending = False
        self._idle_modal_shown = False
        self._idle_away_started_ts = 0.0
        self._idle_flagged_pre_sec = 0
        self._locked_streak_sec = 0
        self.window = None
        self._is_updating = False

        # Watchdog & multi-monitor blackout state
        self._break_watchdog_gen = 0
        self._break_watchdog_stop = threading.Event()
        self._secondary_blackout_forms = []

        # System Tray references (kept alive to prevent GC)
        self._tray_icon = None
        self._tray_menu = None
        self._tray_win_icon = None
        self._tray_refs = []

        # Global Hotkey listener state
        self._hotkey_thread = None
        self._hotkey_thread_id = 0
        self._hotkey_stop = threading.Event()

        # Productivity Modules
        self.checklist = MicroChecklist(
            self.config.get("checklist_tasks", []),
            active_index=self.config.get("active_task_index", 0)
        )
        self._last_task_save_mono = time.monotonic()
        self.brain_dump = BrainDumpManager(self.config.get("brain_dump_notes", []))

        self.distraction_monitor = DistractionMonitor(
            brain_dump_manager=self.brain_dump,
            on_barrier_trigger=self._on_distraction_barrier
        )
        self.distraction_monitor.barrier_enabled = bool(self.config.get("friction_barrier_enabled", True))
        if hasattr(self.distraction_monitor, "set_barrier_grace_seconds"):
            self.distraction_monitor.set_barrier_grace_seconds(self.config.get("barrier_grace_seconds", 5))

        # Background countdown timer thread
        self.timer_thread = threading.Thread(target=self._timer_loop, daemon=True)

    def _persist_config_fields(self, fields_dict):
        """Atomically updates only the specified config keys without overwriting daily_usage."""
        def _mutator(cfg):
            for k, v in fields_dict.items():
                cfg[k] = copy.deepcopy(v)

        updated = update_config(_mutator)
        with self._state_lock:
            self.config = updated
        return updated

    def attach_window(self, window):
        self.window = window
        self.window.events.loaded += self._on_window_loaded
        self.window.events.closing += self._on_window_closing
        self.window.events.closed += self._on_window_closed
        self.timer_thread.start()
        if bool(self.config.get("global_hotkeys_enabled", True)):
            self._start_hotkey_listener()

    def _on_window_loaded(self):
        """Initial state push to webview + icon, tray, and screen clamping setup."""
        with self._state_lock:
            cfg_payload = copy.deepcopy(self.config)
            stats = {
                "completed": self.completed_today,
                "minutes": self.total_focus_min
            }
        cfg_payload["active_task_index"] = self.checklist.active_index
        cfg_payload["app_version"] = APP_VERSION
        cfg_payload["youtube_fb_study_active"] = bool(
            self.distraction_monitor.is_youtube_fb_study_enabled()
        )
        cfg_payload["start_with_windows"] = bool(is_windows_startup_enabled())

        js_code = (
            f"window.initAppState({json.dumps(cfg_payload)}, "
            f"{json.dumps(stats)}, "
            f"{json.dumps(self.checklist.tasks)}, "
            f"{json.dumps(self.brain_dump.get_notes())});"
        )
        self.eval_js(js_code)

        def _init_ui_chrome(nf):
            try:
                if hasattr(nf, 'Handle'):
                    hwnd = nf.Handle.ToInt64()
                    if hwnd:
                        apply_app_icon(hwnd)
            except Exception as e:
                logger.debug("Initial apply_app_icon failed: %s", e)
            try:
                self._clamp_window_on_ui(nf, 520, 720, 480, 560)
            except Exception as e:
                logger.debug("Initial window clamp failed: %s", e)
            try:
                self._init_system_tray_on_ui(nf)
            except Exception as e:
                logger.debug("System tray init failed: %s", e)

        def _deferred_setup():
            time.sleep(0.2)
            if not self._run_on_ui_thread(_init_ui_chrome):
                try:
                    hwnd = user32.FindWindowW(None, APP_TITLE)
                    if hwnd:
                        apply_app_icon(hwnd)
                except Exception as e:
                    logger.debug("Fallback FindWindowW apply_app_icon failed: %s", e)

        threading.Thread(target=_deferred_setup, daemon=True).start()

        def _check_update_deferred():
            time.sleep(3.0)
            try:
                res = check_github_update()
                if res.get("has_update"):
                    self.eval_js(f"window.onUpdateAvailable && window.onUpdateAvailable({json.dumps(res)});")
            except Exception as e:
                logger.debug("Deferred update check failed: %s", e)

        threading.Thread(target=_check_update_deferred, daemon=True).start()

    def _hide_window_to_tray(self):
        """Hides the main window to tray and cleans up break overlay state if in Soft Break."""
        with self._state_lock:
            cur_state = self.state
            was_fullscreen = self.is_fullscreen_overlay
            if cur_state == STATE_BREAK:
                self.is_fullscreen_overlay = False

        def _hide_to_tray(nf):
            if cur_state == STATE_BREAK or was_fullscreen:
                self._close_secondary_blackout_forms_on_ui()
                if getattr(nf, 'is_fullscreen', False):
                    nf.toggle_fullscreen()
                nf.TopMost = False
            nf.Hide()

        return self._run_on_ui_thread(_hide_to_tray)

    def _on_window_closing(self):
        """Handles Alt+F4 / OS close requests (F-14 + System Tray)."""
        with self._state_lock:
            in_hardcore_break = (
                self.state == STATE_BREAK
                and bool(self.config.get("hardcore_mode", False))
                and self.enforcement_mode != "lock"
            )
            force_quit = self._force_quit
            minimize_to_tray = bool(self.config.get("minimize_to_tray", True))

        if in_hardcore_break:
            return False

        if minimize_to_tray and not force_quit and self._tray_icon is not None:
            if self._hide_window_to_tray():
                return False

        # Proceeding to close: flush state cleanly
        self._flush_runtime_state()
        return True

    def _on_window_closed(self):
        self.on_close()

    def _run_on_ui_thread(self, fn):
        """
        Non-blocking dispatcher to execute WinForms/Win32 UI mutations safely on the UI thread.
        """
        if not self.window or not self.is_running:
            return False
        try:
            native_form = getattr(self.window, 'native', None)
            if native_form and hasattr(native_form, 'BeginInvoke'):
                if hasattr(native_form, 'IsDisposed') and native_form.IsDisposed:
                    return False
                global DotNetAction
                if DotNetAction is None:
                    try:
                        from System import Action as SysAction
                        DotNetAction = SysAction
                    except Exception as e:
                        logger.debug("System.Action import failed: %s", e)
                if DotNetAction:
                    def _dispatch_ui():
                        try:
                            if not (hasattr(native_form, 'IsDisposed') and native_form.IsDisposed):
                                fn(native_form)
                        except Exception as e:
                            logger.debug("UI thread callback failed: %s", e)

                    native_form.BeginInvoke(DotNetAction(_dispatch_ui))
                    return True
        except Exception as e:
            logger.debug("_run_on_ui_thread failed: %s", e)
        return False

    def _init_system_tray_on_ui(self, nf):
        """Creates the WinForms NotifyIcon and context menu on the UI thread."""
        if WinForms is None or Drawing is None or self._tray_icon is not None:
            return
        tray = WinForms.NotifyIcon()
        tray.Text = "Focus Flow • Pomodoro Pro"

        if os.path.exists(APP_ICON_PATH):
            try:
                self._tray_win_icon = Drawing.Icon(APP_ICON_PATH)
                tray.Icon = self._tray_win_icon
            except Exception as e:
                logger.debug("Loading tray icon failed: %s", e)
        if tray.Icon is None and hasattr(nf, 'Icon') and nf.Icon is not None:
            tray.Icon = nf.Icon

        menu = WinForms.ContextMenuStrip()
        item_open = WinForms.ToolStripMenuItem("Mở Focus Flow")
        item_pause = WinForms.ToolStripMenuItem("Tạm dừng / Tiếp tục")
        item_mini = WinForms.ToolStripMenuItem("Thu gọn Mini HUD")
        item_quit = WinForms.ToolStripMenuItem("Thoát hoàn toàn")

        def _on_open(_sender=None, _args=None):
            threading.Thread(target=self._restore_from_tray_or_minimized, daemon=True).start()

        def _on_toggle_pause(_sender=None, _args=None):
            def _act():
                with self._state_lock:
                    cur_state = self.state
                if cur_state == STATE_BREAK:
                    return
                if cur_state == STATE_IDLE:
                    self.start_timer()
                else:
                    self.toggle_pause()
            threading.Thread(target=_act, daemon=True).start()

        def _on_toggle_mini(_sender=None, _args=None):
            def _act():
                with self._state_lock:
                    if self.state == STATE_BREAK or self._reflection_pending:
                        return
                target_mini = not self.is_mini_mode
                self._ensure_window_visible()
                self.set_mini_mode(target_mini)
            threading.Thread(target=_act, daemon=True).start()

        def _on_menu_opening(_sender=None, _args=None):
            try:
                item_mini.Text = "Mở rộng cửa sổ chính" if self.is_mini_mode else "Thu gọn Mini HUD"
                with self._state_lock:
                    in_break = (self.state == STATE_BREAK)
                item_pause.Enabled = not in_break
            except Exception as e:
                logger.debug("Tray menu Opening handler failed: %s", e)

        def _on_quit(_sender=None, _args=None):
            def _act():
                res = self.quit_app()
                if res == "in_break":
                    def _show_tip(_nf):
                        if self._tray_icon is not None and WinForms is not None:
                            try:
                                self._tray_icon.ShowBalloonTip(
                                    3000,
                                    "Chế độ Kỷ luật nghiêm ngặt",
                                    "Không thể thoát ứng dụng trong giờ nghỉ Hardcore Break.",
                                    WinForms.ToolTipIcon.Warning,
                                )
                            except Exception as e:
                                logger.debug("Tray ShowBalloonTip failed: %s", e)
                    self._run_on_ui_thread(_show_tip)
            threading.Thread(target=_act, daemon=True).start()

        item_open.Click += _on_open
        item_pause.Click += _on_toggle_pause
        item_mini.Click += _on_toggle_mini
        item_quit.Click += _on_quit
        menu.Opening += _on_menu_opening
        tray.DoubleClick += _on_open

        menu.Items.Add(item_open)
        menu.Items.Add(item_pause)
        menu.Items.Add(item_mini)
        menu.Items.Add(WinForms.ToolStripSeparator())
        menu.Items.Add(item_quit)

        tray.ContextMenuStrip = menu
        tray.Visible = True

        self._tray_icon = tray
        self._tray_menu = menu
        self._tray_refs = [
            item_open, item_pause, item_mini, item_quit,
            _on_open, _on_toggle_pause, _on_toggle_mini, _on_menu_opening, _on_quit,
        ]

    def _dispose_system_tray_on_ui(self):
        """Disposes the WinForms NotifyIcon cleanly."""
        tray = self._tray_icon
        menu = self._tray_menu
        win_icon = self._tray_win_icon
        self._tray_icon = None
        self._tray_menu = None
        self._tray_win_icon = None
        self._tray_refs = []
        if tray is not None:
            try:
                tray.Visible = False
                tray.Dispose()
            except Exception as e:
                logger.debug("Tray Dispose failed: %s", e)
        if menu is not None:
            try:
                menu.Dispose()
            except Exception as e:
                logger.debug("Tray menu Dispose failed: %s", e)
        if win_icon is not None:
            try:
                win_icon.Dispose()
            except Exception as e:
                logger.debug("Tray icon Dispose failed: %s", e)

    def _ensure_window_visible(self):
        """Shows and unminimizes the main window without altering mini-mode state."""
        def _show_ui(nf):
            if not nf.Visible:
                nf.Show()
            hwnd = nf.Handle.ToInt64() if hasattr(nf, 'Handle') else 0
            if hwnd:
                if user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                else:
                    user32.ShowWindow(hwnd, 5)  # SW_SHOW
                user32.SetForegroundWindow(hwnd)

        if not self._run_on_ui_thread(_show_ui) and self.window:
            try:
                self.window.show()
                self.window.restore()
            except Exception as e:
                logger.debug("_ensure_window_visible fallback failed: %s", e)

    def _restore_from_tray_or_minimized(self):
        """Restores the window from System Tray or taskbar and brings it to front."""
        with self._state_lock:
            in_break = (self.state == STATE_BREAK)
        if in_break:
            self._ensure_window_visible()
            return
        if self.is_mini_mode:
            self.restore_full_window()
        else:
            def _restore_ui(nf):
                if not nf.Visible:
                    nf.Show()
                hwnd = nf.Handle.ToInt64() if hasattr(nf, 'Handle') else 0
                if hwnd and user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, 9)
                self._clamp_window_on_ui(nf, 520, 720, 480, 560)
                if hwnd:
                    user32.SetForegroundWindow(hwnd)

            if not self._run_on_ui_thread(_restore_ui):
                self._ensure_window_visible()

    def _clamp_window_on_ui(self, nf, target_w=520, target_h=720, min_w=480, min_h=560):
        """
        Clamps window size to <= 92% of the current monitor WorkingArea and brings
        offscreen windows back onto the primary screen (F-18, F-28).
        Must run on the WinForms UI thread.
        """
        if WinForms is None or Drawing is None:
            return
        scale = float(getattr(nf, '_scale', 1.0) or 1.0)
        screens = list(WinForms.Screen.AllScreens)
        if not screens:
            return

        bounds = nf.Bounds
        is_visible_on_any = any(scr.WorkingArea.IntersectsWith(bounds) for scr in screens)
        scr = WinForms.Screen.FromControl(nf) if is_visible_on_any else WinForms.Screen.PrimaryScreen
        wa = scr.WorkingArea

        max_logical_w = max(240, int((wa.Width * 0.92) / scale))
        max_logical_h = max(200, int((wa.Height * 0.92) / scale))
        clamped_w = min(int(target_w), max_logical_w)
        clamped_h = min(int(target_h), max_logical_h)
        eff_min_w = min(int(min_w), clamped_w)
        eff_min_h = min(int(min_h), clamped_h)

        nf.MinimumSize = Drawing.Size(int(eff_min_w * scale), int(eff_min_h * scale))
        fp_nw = webview.window.FixPoint.NORTH | webview.window.FixPoint.WEST
        nf.resize(clamped_w, clamped_h, fp_nw)

        phys_w = int(clamped_w * scale)
        phys_h = int(clamped_h * scale)
        if not is_visible_on_any:
            new_x = wa.X + max(0, (wa.Width - phys_w) // 2)
            new_y = wa.Y + max(0, (wa.Height - phys_h) // 2)
        else:
            new_x = max(wa.X, min(nf.Location.X, wa.Right - phys_w))
            new_y = max(wa.Y, min(nf.Location.Y, wa.Bottom - phys_h))
        nf.Location = Drawing.Point(int(new_x), int(new_y))

    def _start_hotkey_listener(self):
        """Starts Windows Global Hotkeys listener thread (Ctrl+Alt+Space, M, D)."""
        if self._hotkey_thread and self._hotkey_thread.is_alive():
            return
        self._hotkey_stop.clear()

        def _hotkey_loop():
            MOD_ALT = 0x0001
            MOD_CONTROL = 0x0002
            MOD_NOREPEAT = 0x4000
            MOD_CTRL_ALT = MOD_CONTROL | MOD_ALT | MOD_NOREPEAT
            VK_SPACE = 0x20
            VK_M = 0x4D
            VK_D = 0x44
            WM_HOTKEY = 0x0312

            self._hotkey_thread_id = kernel32.GetCurrentThreadId()
            hotkeys = [
                (1, MOD_CTRL_ALT, VK_SPACE),
                (2, MOD_CTRL_ALT, VK_M),
                (3, MOD_CTRL_ALT, VK_D),
            ]
            registered = []
            for hk_id, mods, vk in hotkeys:
                try:
                    if user32.RegisterHotKey(None, hk_id, mods, vk):
                        registered.append(hk_id)
                    else:
                        logger.debug("RegisterHotKey id=%s failed (err=%s)", hk_id, ctypes.get_last_error())
                except Exception as e:
                    logger.debug("RegisterHotKey id=%s exception: %s", hk_id, e)

            msg = wintypes.MSG()
            try:
                while self.is_running and not self._hotkey_stop.is_set():
                    ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                    if ret <= 0:
                        break
                    if msg.message == WM_HOTKEY:
                        hk_id = int(msg.wParam)
                        threading.Thread(
                            target=self._handle_global_hotkey,
                            args=(hk_id,),
                            daemon=True
                        ).start()
            except Exception as e:
                logger.debug("Global hotkey loop error: %s", e)
            finally:
                for hk_id in registered:
                    try:
                        user32.UnregisterHotKey(None, hk_id)
                    except Exception as e:
                        logger.debug("UnregisterHotKey id=%s failed: %s", hk_id, e)
                self._hotkey_thread_id = 0

        self._hotkey_thread = threading.Thread(target=_hotkey_loop, daemon=True)
        self._hotkey_thread.start()

    def _stop_hotkey_listener(self):
        """Stops the global hotkey thread cleanly via WM_QUIT."""
        self._hotkey_stop.set()
        tid = self._hotkey_thread_id
        if tid:
            try:
                WM_QUIT = 0x0012
                user32.PostThreadMessageW(tid, WM_QUIT, 0, 0)
            except Exception as e:
                logger.debug("PostThreadMessageW(WM_QUIT) failed: %s", e)

    def _handle_global_hotkey(self, hk_id):
        """Dispatches triggered Windows Global Hotkey actions."""
        if not self.is_running:
            return
        with self._state_lock:
            cur_state = self.state
            hardcore = bool(self.config.get("hardcore_mode", False))
            enf_mode = self.enforcement_mode
            reflection_pending = self._reflection_pending

        if hk_id == 1:
            # Ctrl+Alt+Space -> start/pause/resume
            if cur_state == STATE_BREAK and hardcore and enf_mode != "lock":
                return
            if cur_state == STATE_IDLE:
                self.start_timer()
            else:
                self.toggle_pause()
        elif hk_id == 2:
            # Ctrl+Alt+M -> toggle Mini HUD
            if cur_state == STATE_BREAK or reflection_pending:
                return
            self._ensure_window_visible()
            self.toggle_mini_mode()
        elif hk_id == 3:
            # Ctrl+Alt+D -> restore full window & open Quick BrainDump
            if cur_state == STATE_BREAK:
                return
            self._restore_from_tray_or_minimized()
            self.eval_js("window.openQuickBrainDump && window.openQuickBrainDump();")

    def eval_js(self, code):
        """
        Non-blocking, thread-safe JavaScript dispatcher for pywebview on Windows.
        """
        if not self.window or not self.is_running:
            return

        try:
            native_form = getattr(self.window, 'native', None)
            if native_form and hasattr(native_form, 'BeginInvoke'):
                if hasattr(native_form, 'IsDisposed') and native_form.IsDisposed:
                    return
                browser = getattr(native_form, 'browser', None)
                wv = getattr(browser, 'webview', None)
                if wv:
                    global DotNetAction
                    if DotNetAction is None:
                        try:
                            from System import Action as SysAction
                            DotNetAction = SysAction
                        except Exception as e:
                            logger.debug("System.Action import failed: %s", e)
                    if DotNetAction:
                        def _dispatch():
                            try:
                                if self.is_running and wv:
                                    wv.ExecuteScriptAsync(code)
                            except Exception as e:
                                logger.debug("ExecuteScriptAsync failed: %s", e)

                        native_form.BeginInvoke(DotNetAction(_dispatch))
                        return
        except Exception as e:
            logger.debug("eval_js WinForms path failed: %s", e)

        def _bg_eval():
            try:
                if self.window and self.is_running:
                    self.window.evaluate_js(code)
            except Exception as e:
                logger.debug("eval_js fallback failed: %s", e)

        threading.Thread(target=_bg_eval, daemon=True).start()

    def sync_timer_to_js(self):
        with self._state_lock:
            rem = self.remaining_seconds
            tot = self.total_target_seconds
            st = self.state
            sess = self.current_session
            targ = self.target_sessions_val
            comp = self.completed_today
            mins = self.total_focus_min
            mode = self.app_mode
        stats = {"completed": comp, "minutes": mins}
        code = (
            f"window.updateTimer({rem}, {tot}, '{st}', {sess}, "
            f"{targ}, {json.dumps(stats)}, '{mode}');"
        )
        self.eval_js(code)

    def _clear_idle_state(self):
        with self._state_lock:
            self._idle_pending = False
            self._idle_modal_shown = False
            self._idle_flagged_pre_sec = 0
            self._locked_streak_sec = 0
        self.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(false);")

    def set_app_mode(self, mode="study"):
        with self._state_lock:
            if self.state == STATE_BREAK:
                return "in_break"
            prev_mode = self.app_mode
            target_mode = str(mode or "study")
            if target_mode == "movie":
                self._pre_movie_mode = prev_mode if prev_mode != "movie" else getattr(self, "_pre_movie_mode", "study")
                if self._pre_movie_mode == "movie":
                    self._pre_movie_mode = "study"
            self.app_mode = target_mode
            self._eyecare_accumulated_sec = 0
            self._eyecare_last_total_sec = 0
            if self.app_mode == "eyecare":
                self.focus_duration = self.eyecare_focus_duration
                self.break_duration = self.eyecare_break_duration
                self.distraction_monitor.barrier_enabled = False
            elif self.app_mode == "movie":
                self.distraction_monitor.barrier_enabled = False
                self._reflection_pending = False
                self._idle_pending = False
                self._idle_modal_shown = False
                self._idle_flagged_pre_sec = 0
                self._locked_streak_sec = 0
                self.state = STATE_IDLE
                self.prev_state = STATE_IDLE
                self.remaining_seconds = self.movie_duration
                self.total_target_seconds = self.movie_duration
                self._phase_rem_float = float(self.movie_duration)
                self._last_mono = time.monotonic()
                self._last_wall = time.time()
            else:
                self.focus_duration = max(1, int(self.config.get("focus_minutes", 50) or 50)) * 60
                self.break_duration = max(1, int(self.config.get("break_minutes", 10) or 10)) * 60
                self.distraction_monitor.barrier_enabled = bool(
                    self.config.get("friction_barrier_enabled", True)
                )
            is_movie = (self.app_mode == "movie")
        self.eval_js("window.closeAllTransitionModals && window.closeAllTransitionModals();")
        if is_movie:
            self.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(false);")
            self.distraction_monitor.stop_monitoring()
            self.sync_timer_to_js()
        else:
            self.reset_timer()
        return "ok"

    def set_custom_timer(self, minutes, mode=None):
        m = max(1, int(minutes))
        with self._state_lock:
            if self.state == STATE_BREAK:
                return "in_break"
            prev_mode = self.app_mode
            if mode:
                target_mode = "study" if mode == "focus" else str(mode)
                if target_mode == "movie":
                    self._pre_movie_mode = prev_mode if prev_mode != "movie" else getattr(self, "_pre_movie_mode", "study")
                    if self._pre_movie_mode == "movie":
                        self._pre_movie_mode = "study"
                self.app_mode = target_mode
            cur_mode = self.app_mode
            self._reflection_pending = False
            self._eyecare_accumulated_sec = 0
            self._eyecare_last_total_sec = 0
            self._idle_pending = False
            self._idle_modal_shown = False
            self._idle_flagged_pre_sec = 0
            self._locked_streak_sec = 0
            if cur_mode == "movie":
                self.movie_duration = m * 60
                target_dur = self.movie_duration
            elif cur_mode == "eyecare":
                self.eyecare_focus_duration = m * 60
                self.focus_duration = self.eyecare_focus_duration
                target_dur = self.eyecare_focus_duration
            else:
                self.focus_duration = m * 60
                target_dur = self.focus_duration
            self.remaining_seconds = target_dur
            self.total_target_seconds = target_dur
            self._phase_rem_float = float(target_dur)
            self.state = STATE_IDLE
            self.prev_state = STATE_IDLE
            if cur_mode in ("eyecare", "movie"):
                self.distraction_monitor.barrier_enabled = False
            else:
                self.distraction_monitor.barrier_enabled = bool(
                    self.config.get("friction_barrier_enabled", True)
                )

        self.distraction_monitor.stop_monitoring()
        if cur_mode == "study":
            self.distraction_monitor.reset_current_session()
            self.checklist.reset_session_times()
            self.persist_checklist_state()
        self.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(false);")
        self.eval_js("window.closeAllTransitionModals && window.closeAllTransitionModals();")
        self.sync_timer_to_js()
        return "ok"

    def persist_checklist_state(self):
        self._persist_config_fields({
            "checklist_tasks": self.checklist.tasks,
            "active_task_index": int(self.checklist.active_index),
        })
        self._last_task_save_mono = time.monotonic()

    def sync_tasks_to_js(self):
        self.persist_checklist_state()
        code = f"window.updateTasks({json.dumps(self.checklist.tasks)}, {int(self.checklist.active_index)});"
        self.eval_js(code)

    def sync_parking_to_js(self):
        notes = self.brain_dump.get_notes()
        self._persist_config_fields({"brain_dump_notes": notes})
        code = f"window.updateParking({json.dumps(notes)});"
        self.eval_js(code)

    def _timer_loop(self):
        """Monotonic + wall-clock Sleep/Hibernate-aware 1-second countdown loop."""
        prev_unbiased = _get_unbiased_seconds()
        while self.is_running:
            time.sleep(1.0)
            if not self.is_running:
                break

            now_mono = time.monotonic()
            now_wall = time.time()
            now_unbiased = _get_unbiased_seconds()

            # 1. Midnight date rollover check (F-13)
            now_day = time.strftime("%Y-%m-%d")
            date_changed = False
            preserve_session = False
            with self._state_lock:
                if now_day != self.current_date:
                    date_changed = True
                    self.current_date = now_day
                    preserve_session = self.state in (STATE_FOCUS, STATE_PAUSED)
                    history = self.config.get("daily_history")
                    if not isinstance(history, dict):
                        history = {}
                    today_data = history.get(now_day)
                    if not isinstance(today_data, dict):
                        today_data = {}
                    self.completed_today = int(today_data.get("sessions", 0) or 0)
                    self.total_focus_min = int(today_data.get("minutes", 0) or 0)
                    self.current_session = self.completed_today + 1
                    comp_snap = self.completed_today
                    mins_snap = self.total_focus_min

            if date_changed:
                self._persist_config_fields({
                    "completed_sessions": comp_snap,
                    "total_focus_minutes": mins_snap,
                })
                if self.distraction_monitor:
                    self.distraction_monitor.on_date_changed(
                        now_day, preserve_session=preserve_session
                    )
                self.sync_timer_to_js()

            # Snapshot active phase state & compute elapsed deltas
            with self._state_lock:
                cur_state = self.state
                cur_mode = self.app_mode
                idle_pending = self._idle_pending
                idle_modal_shown = self._idle_modal_shown
                idle_detect_enabled = bool(self.config.get("idle_detection_enabled", True))
                mono_delta = max(0.0, now_mono - self._last_mono)
                wall_delta = now_wall - self._last_wall
                self._last_mono = now_mono
                self._last_wall = now_wall

            unbiased_delta = (
                max(0.0, now_unbiased - prev_unbiased)
                if (now_unbiased > 0.0 and prev_unbiased > 0.0)
                else mono_delta
            )
            prev_unbiased = now_unbiased

            # Detect Windows Sleep / Hibernate wake
            sleep_jump = wall_delta > 0 and (wall_delta - mono_delta) > 5.0
            s0ix_sleep = mono_delta > 5.0 and unbiased_delta < 5.0
            is_sleep_wake = sleep_jump or s0ix_sleep

            if cur_state == STATE_FOCUS:
                should_idle_pause = False
                idle_sec = 0

                if (
                    not is_sleep_wake
                    and idle_detect_enabled
                    and cur_mode not in ("eyecare", "movie")
                    and not idle_pending
                ):
                    if is_windows_desktop_locked():
                        with self._state_lock:
                            self._locked_streak_sec += 1
                            streak = self._locked_streak_sec
                        if streak >= LOCK_IDLE_SECONDS:
                            should_idle_pause = True
                            idle_sec = streak
                    else:
                        with self._state_lock:
                            self._locked_streak_sec = 0
                        if not self.distraction_monitor.is_passive_media_active():
                            idle_sec = get_windows_idle_seconds()
                            if idle_sec >= IDLE_THRESHOLD_SECONDS:
                                should_idle_pause = True
                elif is_sleep_wake:
                    with self._state_lock:
                        self._locked_streak_sec = 0

                if should_idle_pause:
                    transitioned = False
                    with self._state_lock:
                        if self.state == STATE_FOCUS and not self._idle_pending:
                            studied_sec = max(0, self.total_target_seconds - self.remaining_seconds)
                            self._idle_flagged_pre_sec = min(idle_sec, studied_sec)
                            self._idle_away_started_ts = now_wall - idle_sec
                            self._idle_pending = True
                            self._idle_modal_shown = False
                            self._locked_streak_sec = 0
                            self.prev_state = STATE_FOCUS
                            self.state = STATE_PAUSED
                            transitioned = True
                    if transitioned:
                        self.distraction_monitor.stop_monitoring()
                        self.persist_checklist_state()
                        self.sync_timer_to_js()
                        self.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(true);")
                else:
                    # Effective focus delta excludes sleep jump
                    eff_delta = min(mono_delta, unbiased_delta) if is_sleep_wake else mono_delta
                    nudge_msgs = []
                    finish_focus = False
                    delta_int = 0
                    prev_rem = 0
                    new_rem = 0
                    total_target = 0

                    with self._state_lock:
                        if self.state == STATE_FOCUS:
                            prev_rem = self.remaining_seconds
                            total_target = self.total_target_seconds
                            self._phase_rem_float = max(0.0, self._phase_rem_float - eff_delta)
                            new_rem = max(0, int(round(self._phase_rem_float)))
                            self.remaining_seconds = new_rem
                            delta_int = max(0, prev_rem - new_rem)
                            if new_rem <= 0:
                                finish_focus = True
                            elif delta_int > 0:
                                nudge_msgs = self._collect_productivity_nudges(
                                    prev_rem, new_rem, total_target, cur_mode
                                )

                    if delta_int > 0 and cur_mode == "study":
                        tick_info = self.checklist.tick_active_task(delta_int)
                    else:
                        tick_info = None

                    if finish_focus:
                        self._on_focus_finished()
                    else:
                        for js_call in nudge_msgs:
                            self.eval_js(js_call)
                        if tick_info:
                            self.eval_js(
                                f"window.updateTaskTimes && window.updateTaskTimes({json.dumps(tick_info)});"
                            )
                        if cur_mode == "study" and now_mono - self._last_task_save_mono >= 15.0:
                            self.persist_checklist_state()
                        self.sync_timer_to_js()

            elif cur_state == STATE_PAUSED and idle_pending and not idle_modal_shown:
                if not is_windows_desktop_locked() and get_windows_idle_seconds() < 5:
                    total_away = 0
                    flagged_pre = 0
                    show_modal = False
                    with self._state_lock:
                        if self.state == STATE_PAUSED and self._idle_pending and not self._idle_modal_shown:
                            self._idle_modal_shown = True
                            flagged_pre = self._idle_flagged_pre_sec
                            total_away = max(flagged_pre, int(now_wall - self._idle_away_started_ts))
                            show_modal = True
                    if show_modal:
                        if self.is_mini_mode:
                            self.restore_full_window()
                        self.eval_js(
                            f"window.showIdleReturnModal && window.showIdleReturnModal({int(total_away)}, {int(flagged_pre)});"
                        )

            elif cur_state == STATE_BREAK:
                eff_break_delta = max(wall_delta, mono_delta) if is_sleep_wake else mono_delta
                finish_break = False
                with self._state_lock:
                    if self.state == STATE_BREAK:
                        self._phase_rem_float = max(0.0, self._phase_rem_float - eff_break_delta)
                        new_rem = max(0, int(round(self._phase_rem_float)))
                        self.remaining_seconds = new_rem
                        if new_rem <= 0:
                            finish_break = True
                if finish_break:
                    self._on_break_finished(auto_start=True)
                else:
                    self.sync_timer_to_js()

    def _collect_productivity_nudges(self, prev_rem, new_rem, total_target, app_mode="study"):
        """
        Computes nudge JS calls for threshold crossings using total_target_seconds (F-07).
        Called under _state_lock; returns list of JS snippets to run outside lock.
        """
        calls = []
        if total_target <= 0:
            return calls

        if app_mode == "study":
            halfway_sec = total_target // 2
            if (
                self.config.get("halfway_nudge_enabled", True)
                and halfway_sec > 0
                and prev_rem > halfway_sec >= new_rem
            ):
                calls.append("window.showToast('⏳ Đã đi được một nửa ca học! Giữ vững nhịp độ nhé.');")

            if (
                self.config.get("wrapup_nudge_enabled", True)
                and total_target > 180
                and prev_rem > 180 >= new_rem
            ):
                calls.append("window.showToast('🏁 Còn 3 phút! Hãy tổng kết nội dung và hoàn thiện mục tiêu.');")

        if app_mode in ("study", "eyecare"):
            if (
                total_target >= 300
                and prev_rem > 60 >= new_rem
            ):
                calls.append("window.showPreBreakWarning && window.showPreBreakWarning(60);")

            if self.config.get("eye_care_enabled", True):
                prev_elapsed = max(0, total_target - prev_rem)
                new_elapsed = max(0, total_target - new_rem)
                if (new_elapsed // 1200) > (prev_elapsed // 1200) and new_rem > 300:
                    calls.append("window.startEyeMicroBreak && window.startEyeMicroBreak(20);")

        return calls

    def _on_distraction_barrier(self, title, hwnd):
        """Called when DistractionMonitor catches an off-task window."""
        self.current_distracted_hwnd = hwnd
        auto_focus = bool(self.config.get("barrier_auto_focus", True))
        if auto_focus and self.is_mini_mode:
            self.restore_full_window()

        last_key = getattr(self.distraction_monitor, "last_distracted_key", "") or ""
        is_flexible = any(p in last_key for p in ("youtube", "facebook", "reddit", "x_"))
        if not auto_focus and self.is_mini_mode:
            self.eval_js(
                f"window.showMiniDistractionAlert && window.showMiniDistractionAlert({json.dumps(title)});"
            )
        else:
            self.eval_js(f"window.showFrictionBarrier({json.dumps(title)}, {json.dumps(is_flexible)});")
        self.sync_parking_to_js()

        if auto_focus:
            def _bring_to_front(native_form):
                if not native_form.Visible:
                    native_form.Show()
                w_hwnd = native_form.Handle.ToInt64() if hasattr(native_form, 'Handle') else 0
                if w_hwnd:
                    if user32.IsIconic(w_hwnd):
                        user32.ShowWindow(w_hwnd, 9)  # SW_RESTORE
                    user32.SetForegroundWindow(w_hwnd)

            if not self._run_on_ui_thread(_bring_to_front):
                try:
                    self.window.restore()
                except Exception as e:
                    logger.debug("Fallback window.restore in barrier failed: %s", e)

    def start_timer(self):
        play_sound = False
        start_mon = False
        do_sync = False

        with self._state_lock:
            if self._reflection_pending:
                return
            self._idle_pending = False
            self._idle_modal_shown = False
            self._idle_flagged_pre_sec = 0
            self._locked_streak_sec = 0

            if self.state == STATE_IDLE:
                if self.app_mode == "eyecare":
                    dur = self.eyecare_focus_duration
                    self._eyecare_accumulated_sec = 0
                    self._eyecare_last_total_sec = 0
                elif self.app_mode == "movie":
                    dur = self.movie_duration
                else:
                    dur = self.focus_duration
                self.state = STATE_FOCUS
                self.prev_state = STATE_FOCUS
                self.remaining_seconds = dur
                self.total_target_seconds = dur
                self._phase_rem_float = float(dur)
                self._last_mono = time.monotonic()
                self._last_wall = time.time()
                play_sound = True
                start_mon = (self.app_mode == "study")
                do_sync = True
            elif self.state == STATE_PAUSED:
                self.state = self.prev_state if self.prev_state != STATE_IDLE else STATE_FOCUS
                self._last_mono = time.monotonic()
                self._last_wall = time.time()
                if self.state == STATE_FOCUS and self.app_mode == "study":
                    start_mon = True
                do_sync = True

        self.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(false);")
        if play_sound:
            play_focus_sound()
        if start_mon:
            self.distraction_monitor.start_monitoring()
        if do_sync:
            self.sync_timer_to_js()

    def toggle_pause(self):
        action = None
        is_study = False
        with self._state_lock:
            if self._reflection_pending:
                return
            if (
                self.state == STATE_BREAK
                and bool(self.config.get("hardcore_mode", False))
                and self.enforcement_mode != "lock"
            ):
                return
            is_study = (self.app_mode == "study")
            if self.state in (STATE_FOCUS, STATE_BREAK):
                self.prev_state = self.state
                self.state = STATE_PAUSED
                action = "paused"
            elif self.state == STATE_PAUSED:
                self._idle_pending = False
                self._idle_modal_shown = False
                self._idle_flagged_pre_sec = 0
                self._locked_streak_sec = 0
                self.state = self.prev_state if self.prev_state != STATE_IDLE else STATE_FOCUS
                self._last_mono = time.monotonic()
                self._last_wall = time.time()
                action = "resumed_focus" if self.state == STATE_FOCUS else "resumed_other"

        if action == "paused":
            self.distraction_monitor.stop_monitoring()
            if is_study:
                self.persist_checklist_state()
            self.sync_timer_to_js()
        elif action in ("resumed_focus", "resumed_other"):
            self.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(false);")
            if action == "resumed_focus" and is_study:
                self.distraction_monitor.start_monitoring()
            self.sync_timer_to_js()

    def reset_timer(self):
        with self._state_lock:
            if (
                self.state == STATE_BREAK
                and bool(self.config.get("hardcore_mode", False))
                and self.enforcement_mode != "lock"
            ):
                return
            if self.app_mode == "movie":
                pre = getattr(self, "_pre_movie_mode", "study")
                if pre == "movie":
                    pre = "study"
                self.app_mode = pre
                if pre == "eyecare":
                    self.focus_duration = self.eyecare_focus_duration
                    self.break_duration = self.eyecare_break_duration
                    self.distraction_monitor.barrier_enabled = False
                else:
                    self.focus_duration = max(1, int(self.config.get("focus_minutes", 50) or 50)) * 60
                    self.break_duration = max(1, int(self.config.get("break_minutes", 10) or 10)) * 60
                    self.distraction_monitor.barrier_enabled = bool(
                        self.config.get("friction_barrier_enabled", True)
                    )
            cur_mode = self.app_mode
            self._reflection_pending = False
            self._eyecare_accumulated_sec = 0
            self._eyecare_last_total_sec = 0
            self._idle_pending = False
            self._idle_modal_shown = False
            self._idle_flagged_pre_sec = 0
            self._locked_streak_sec = 0
            dur = self.eyecare_focus_duration if cur_mode == "eyecare" else self.focus_duration
            self.state = STATE_IDLE
            self.prev_state = STATE_IDLE
            self.remaining_seconds = dur
            self.total_target_seconds = dur
            self._phase_rem_float = float(dur)
            self._last_mono = time.monotonic()
            self._last_wall = time.time()

        self.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(false);")
        self.distraction_monitor.stop_monitoring()
        if cur_mode == "study":
            self.distraction_monitor.reset_current_session()
            self.checklist.reset_session_times()
            self.persist_checklist_state()
        self.sync_timer_to_js()

    def skip_phase(self):
        with self._state_lock:
            if self._reflection_pending:
                action = "enter_break"
            elif self.state == STATE_FOCUS:
                action = "finish_focus"
            elif self.state == STATE_BREAK:
                action = "finish_break"
            elif self.state == STATE_PAUSED:
                if self.prev_state == STATE_BREAK:
                    action = "finish_break"
                else:
                    action = "finish_focus"
            else:
                return

        if action == "enter_break":
            self.enter_break_mode()
        elif action == "finish_focus":
            self._on_focus_finished()
        elif action == "finish_break":
            self._on_break_finished(auto_start=False)

    def _on_focus_finished(self):
        eyecare_actual_minutes = 0
        eyecare_break_minutes = 10
        with self._state_lock:
            if self._reflection_pending or self.state not in (STATE_FOCUS, STATE_PAUSED):
                return
            app_mode = self.app_mode
            reflection_enabled = bool(self.config.get("reflection_enabled", False))
            elapsed_seconds = max(0, self.total_target_seconds - max(0, self.remaining_seconds))
            actual_minutes = int(round(elapsed_seconds / 60))
            finished_session = self.current_session
            self._idle_pending = False
            self._idle_modal_shown = False
            self._idle_flagged_pre_sec = 0
            self._locked_streak_sec = 0

            if app_mode == "movie":
                # Free leisure/movie mode: do NOT touch checklist, study stats, or archive
                pre_mode = getattr(self, "_pre_movie_mode", "study")
                if pre_mode == "movie":
                    pre_mode = "study"
                self.app_mode = pre_mode
                if pre_mode == "eyecare":
                    self.focus_duration = self.eyecare_focus_duration
                    self.break_duration = self.eyecare_break_duration
                    self.distraction_monitor.barrier_enabled = False
                    next_dur = self.eyecare_focus_duration
                else:
                    self.focus_duration = max(1, int(self.config.get("focus_minutes", 50) or 50)) * 60
                    self.break_duration = max(1, int(self.config.get("break_minutes", 10) or 10)) * 60
                    self.distraction_monitor.barrier_enabled = bool(
                        self.config.get("friction_barrier_enabled", True)
                    )
                    next_dur = self.focus_duration
                self._reflection_pending = False
                self.state = STATE_IDLE
                self.prev_state = STATE_IDLE
                self.remaining_seconds = next_dur
                self.total_target_seconds = next_dur
                self._phase_rem_float = float(next_dur)
                self._last_mono = time.monotonic()
                self._last_wall = time.time()
            elif app_mode == "eyecare":
                self._reflection_pending = True
                self.state = STATE_PAUSED
                self.prev_state = STATE_IDLE
                total_eyecare_sec = int(getattr(self, "_eyecare_accumulated_sec", 0) or 0) + elapsed_seconds
                eyecare_actual_minutes = int(round(total_eyecare_sec / 60))
                self._eyecare_last_total_sec = total_eyecare_sec
                self._eyecare_accumulated_sec = 0
                eyecare_break_minutes = max(1, self.break_duration // 60)
            else:
                self._last_finished_session_num = finished_session
                self._reflection_pending = reflection_enabled
                self.state = STATE_PAUSED
                self.prev_state = STATE_IDLE
                if actual_minutes > 0:
                    self.completed_today += 1
                    self.total_focus_min += actual_minutes
                comp_snap = self.completed_today
                mins_snap = self.total_focus_min

        play_break_sound()
        self.distraction_monitor.stop_monitoring()
        self.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(false);")

        if app_mode == "movie":
            if self.is_mini_mode:
                self.restore_full_window()
            self.sync_timer_to_js()
            self.eval_js(
                f"window.showMovieFinishedModal && window.showMovieFinishedModal({int(actual_minutes)});"
            )
            return

        if app_mode == "eyecare":
            if self.is_mini_mode:
                self.restore_full_window()
            self.sync_timer_to_js()
            eyecare_payload = {
                "actual_minutes": eyecare_actual_minutes,
                "break_minutes": eyecare_break_minutes,
            }
            self.eval_js(
                f"window.showEyeCareFinishedModal && window.showEyeCareFinishedModal({json.dumps(eyecare_payload)});"
            )
            return

        if actual_minutes > 0:
            today_key = time.strftime("%Y-%m-%d")

            def _update_stats_cfg(cfg):
                cfg["completed_sessions"] = comp_snap
                cfg["total_focus_minutes"] = mins_snap
                hist = cfg.get("daily_history")
                if not isinstance(hist, dict):
                    hist = {}
                hist[today_key] = {"sessions": comp_snap, "minutes": mins_snap}
                cfg["daily_history"] = hist

            updated = update_config(_update_stats_cfg)
            with self._state_lock:
                self.config = updated

        # Purely evaluate THIS finished session (Study mode only)
        purity_data = self.distraction_monitor.get_session_purity_stats(
            max(1, actual_minutes) if actual_minutes > 0 else 1
        )

        if actual_minutes > 0:
            session_tasks = self.checklist.get_session_tasks_breakdown()
            goal_text = session_tasks[0]["text"] if session_tasks else ""
            if not goal_text:
                tasks_snap = self.checklist.tasks
                active_idx = self.checklist.active_index
                if 0 <= active_idx < len(tasks_snap) and not tasks_snap[active_idx].get("done"):
                    goal_text = tasks_snap[active_idx].get("text", "")
                else:
                    for t in tasks_snap:
                        if not t.get("done"):
                            goal_text = t.get("text", "")
                            break
                    if not goal_text and tasks_snap:
                        goal_text = tasks_snap[0].get("text", "")
            self.distraction_monitor.archive_completed_session(
                finished_session, actual_minutes, goal_text, tasks_breakdown=session_tasks
            )
        else:
            self.distraction_monitor.reset_current_session()
        self.checklist.reset_session_times()
        self.persist_checklist_state()

        if reflection_enabled:
            if self.is_mini_mode:
                self.restore_full_window()
            self.sync_timer_to_js()
            self.eval_js(
                f"window.showReflectionModal && window.showReflectionModal({finished_session}, {json.dumps(purity_data)});"
            )
        else:
            # Smoothly transition straight into Break without forced Reflection modal
            self.enter_break_mode()

    def enter_break_mode(self):
        with self._state_lock:
            self._reflection_pending = False
            self._eyecare_accumulated_sec = 0
            self._eyecare_last_total_sec = 0
            self._idle_pending = False
            self._idle_modal_shown = False
            self._idle_flagged_pre_sec = 0
            self._locked_streak_sec = 0
            self.state = STATE_BREAK
            self.prev_state = STATE_BREAK
            dur = self.eyecare_break_duration if self.app_mode == "eyecare" else self.break_duration
            self.remaining_seconds = dur
            self.total_target_seconds = dur
            self._phase_rem_float = float(dur)
            self._last_mono = time.monotonic()
            self._last_wall = time.time()
            hardcore_mode = bool(self.config.get("hardcore_mode", False))
            enf_mode = self.enforcement_mode
            is_hardcore_rest = bool(hardcore_mode and enf_mode != "lock")

        with self._mini_mode_lock:
            self.is_mini_mode = False

        self.eval_js("window.closeAllTransitionModals && window.closeAllTransitionModals();")
        self.eval_js("document.body.classList.remove('mini-mode');")
        self.sync_timer_to_js()

        if enf_mode == "lock":
            # Lock workstation cleanly without stacking fullscreen watchdog blocker behind it
            self.eval_js(f"window.showRestModal && window.showRestModal({json.dumps(is_hardcore_rest)});")
            lock_workstation()
            return

        # Fullscreen Zen Rest overlay + Multi-monitor blackout (F-21)
        if self.window:
            self.is_fullscreen_overlay = True

            def _enter_break_ui(nf):
                if not nf.Visible:
                    nf.Show()
                hwnd = nf.Handle.ToInt64() if hasattr(nf, 'Handle') else 0
                if hwnd and user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, 9)
                if not getattr(nf, 'is_fullscreen', False):
                    nf.toggle_fullscreen()
                nf.TopMost = bool(is_hardcore_rest)

                # Create borderless TopMost black Forms on all secondary monitors (F-21)
                self._create_secondary_blackout_forms_on_ui(nf)

                if hwnd:
                    user32.SetForegroundWindow(hwnd)
                if enf_mode in ("screen_off", "turnoff"):
                    # Turn off monitor ONCE on break entry (do NOT re-blank every 15s)
                    turn_off_monitor(hwnd)

            if not self._run_on_ui_thread(_enter_break_ui):
                try:
                    self.window.toggle_fullscreen()
                    self.window.on_top = bool(is_hardcore_rest)
                except Exception as e:
                    logger.debug("Fallback fullscreen on break entry failed: %s", e)
                if enf_mode in ("screen_off", "turnoff"):
                    turn_off_monitor()

        self.eval_js(f"window.showRestModal && window.showRestModal({json.dumps(is_hardcore_rest)});")

        if is_hardcore_rest:
            self._start_break_watchdog()

    def _create_secondary_blackout_forms_on_ui(self, nf):
        """Creates borderless TopMost black Forms on all secondary monitors on UI thread."""
        self._close_secondary_blackout_forms_on_ui()
        if WinForms is None or Drawing is None:
            return
        try:
            current_screen = WinForms.Screen.FromControl(nf)
            for scr in WinForms.Screen.AllScreens:
                if scr.DeviceName != current_screen.DeviceName:
                    f = WinForms.Form()
                    f.FormBorderStyle = getattr(WinForms.FormBorderStyle, 'None')
                    f.StartPosition = WinForms.FormStartPosition.Manual
                    f.BackColor = Drawing.Color.FromArgb(9, 10, 15)
                    f.TopMost = True
                    f.ShowInTaskbar = False
                    f.Bounds = scr.Bounds
                    f.Show()
                    f.Location = scr.Bounds.Location
                    f.Size = scr.Bounds.Size
                    self._secondary_blackout_forms.append(f)
        except Exception as e:
            logger.debug("_create_secondary_blackout_forms_on_ui failed: %s", e)

    def _close_secondary_blackout_forms_on_ui(self):
        """Closes and disposes all secondary monitor blackout forms on UI thread."""
        forms = list(self._secondary_blackout_forms)
        self._secondary_blackout_forms = []
        for f in forms:
            try:
                if not f.IsDisposed:
                    f.Close()
                    f.Dispose()
            except Exception as e:
                logger.debug("Closing secondary blackout form failed: %s", e)

    def _start_break_watchdog(self):
        """
        Single active Hardcore Break Watchdog (via generation counter + Event).
        Only runs when hardcore_mode is True and enforcement_mode != 'lock'.
        """
        with self._state_lock:
            self._break_watchdog_gen += 1
            my_gen = self._break_watchdog_gen
            self._break_watchdog_stop.clear()

        def _watchdog_loop():
            HWND_TOPMOST = wintypes.HWND(-1)
            SWP_SHOWWINDOW = 0x0040
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001

            while self.is_running and not self._break_watchdog_stop.is_set():
                if self._break_watchdog_stop.wait(1.0):
                    break
                with self._state_lock:
                    if (
                        not self.is_running
                        or self.state != STATE_BREAK
                        or my_gen != self._break_watchdog_gen
                        or not bool(self.config.get("hardcore_mode", False))
                    ):
                        break

                try:
                    native_form = getattr(self.window, 'native', None)
                    if native_form and hasattr(native_form, 'Handle'):
                        w_hwnd = native_form.Handle.ToInt64()
                        if w_hwnd:
                            fg = user32.GetForegroundWindow()
                            if fg:
                                fg_pid = wintypes.DWORD()
                                user32.GetWindowThreadProcessId(fg, ctypes.byref(fg_pid))
                                if fg_pid.value and fg_pid.value != os.getpid():
                                    def _enforce_break_topmost(nf):
                                        if self.state != STATE_BREAK:
                                            return
                                        hwnd_val = nf.Handle.ToInt64()
                                        user32.SetWindowPos(
                                            hwnd_val, HWND_TOPMOST, 0, 0, 0, 0,
                                            SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW
                                        )
                                        user32.SetForegroundWindow(hwnd_val)

                                    self._run_on_ui_thread(_enforce_break_topmost)
                except Exception as e:
                    logger.debug("Break watchdog check failed: %s", e)

        threading.Thread(target=_watchdog_loop, daemon=True).start()

    def _on_break_finished(self, auto_start=False):
        with self._state_lock:
            if self.state != STATE_BREAK and self.prev_state != STATE_BREAK:
                return
            self._break_watchdog_gen += 1
            self._break_watchdog_stop.set()

            cur_mode = self.app_mode
            if cur_mode == "study":
                self.current_session += 1
            if cur_mode == "eyecare":
                self._eyecare_accumulated_sec = 0
                self._eyecare_last_total_sec = 0
            next_dur = (
                self.eyecare_focus_duration
                if cur_mode == "eyecare"
                else self.focus_duration
            )
            self.remaining_seconds = next_dur
            self.total_target_seconds = next_dur
            self._phase_rem_float = float(next_dur)
            self._last_mono = time.monotonic()
            self._last_wall = time.time()
            self._idle_pending = False
            self._idle_modal_shown = False
            self._idle_flagged_pre_sec = 0
            self._locked_streak_sec = 0

            should_auto_start = bool(auto_start) and bool(self.config.get("auto_loop", False))
            if should_auto_start:
                self.state = STATE_FOCUS
                self.prev_state = STATE_FOCUS
            else:
                self.state = STATE_IDLE
                self.prev_state = STATE_IDLE

            was_fullscreen = self.is_fullscreen_overlay
            self.is_fullscreen_overlay = False
            enf_mode = self.enforcement_mode

        play_focus_sound()

        # Exit fullscreen overlay & dispose secondary monitor blackouts cleanly
        if self.window:
            def _restore_after_break(nf):
                self._close_secondary_blackout_forms_on_ui()
                if getattr(nf, 'is_fullscreen', False):
                    nf.toggle_fullscreen()
                nf.TopMost = False
                self._clamp_window_on_ui(nf, 520, 720, 480, 560)

            if not self._run_on_ui_thread(_restore_after_break) and was_fullscreen:
                try:
                    self.window.toggle_fullscreen()
                    self.window.on_top = False
                    self.window.resize(520, 720)
                except Exception as e:
                    logger.debug("Fallback _restore_after_break failed: %s", e)

        if enf_mode in ("screen_off", "turnoff"):
            wake_up_monitor()

        if should_auto_start and cur_mode == "study":
            self.distraction_monitor.start_monitoring()
        else:
            self.distraction_monitor.stop_monitoring()

        self.sync_timer_to_js()
        self.eval_js("window.hideRestModal && window.hideRestModal();")

    def toggle_mini_mode(self):
        with self._state_lock:
            if self.state == STATE_BREAK:
                return "in_break"
            if self._reflection_pending and not self.is_mini_mode:
                return "reflection_pending"
        if not self.window:
            return "no_window"
        with self._mini_mode_lock:
            now = time.monotonic()
            if now - self._last_mini_toggle_ts < 0.35:
                return "debounced"
            self._last_mini_toggle_ts = now
            target = not self.is_mini_mode
            self.is_mini_mode = target
        self._apply_window_mode(target)
        return "ok"

    def set_mini_mode(self, enabled=True):
        target = bool(enabled)
        if target:
            with self._state_lock:
                if self.state == STATE_BREAK:
                    return "in_break"
                if self._reflection_pending:
                    return "reflection_pending"
        if not self.window:
            return "no_window"
        with self._mini_mode_lock:
            self.is_mini_mode = target
        self._apply_window_mode(target)
        return "ok"

    def restore_full_window(self):
        """Restores window from mini HUD mode back to standard clamped full size."""
        if not self.window:
            return
        with self._mini_mode_lock:
            self.is_mini_mode = False
        self._apply_window_mode(False)

    def _apply_window_mode(self, target_mini):
        """Atomically applies window min_size, clamped size, TopMost, and CSS mini-mode on UI thread."""
        def _apply_on_ui(native_form):
            with self._mini_mode_lock:
                is_mini = self.is_mini_mode

            if not native_form.Visible:
                native_form.Show()

            browser = getattr(native_form, 'browser', None)
            wv = getattr(browser, 'webview', None)
            w_hwnd = native_form.Handle.ToInt64() if hasattr(native_form, 'Handle') else 0

            if is_mini:
                if w_hwnd and user32.IsIconic(w_hwnd):
                    user32.ShowWindow(w_hwnd, 9)
                self._clamp_window_on_ui(native_form, 365, 96, 240, 75)
                if self.window:
                    self.window.min_size = (240, 75)
                native_form.TopMost = True
                if wv:
                    wv.ExecuteScriptAsync("document.body.classList.add('mini-mode');")
            else:
                if w_hwnd and user32.IsIconic(w_hwnd):
                    user32.ShowWindow(w_hwnd, 9)  # SW_RESTORE
                self._clamp_window_on_ui(native_form, 520, 720, 480, 560)
                if self.window:
                    self.window.min_size = (480, 560)
                native_form.TopMost = False
                if w_hwnd:
                    user32.SetForegroundWindow(w_hwnd)
                if wv:
                    wv.ExecuteScriptAsync("document.body.classList.remove('mini-mode');")

        if not self._run_on_ui_thread(_apply_on_ui):
            try:
                if target_mini:
                    self.window.min_size = (240, 75)
                    self.window.resize(365, 96)
                    self.window.on_top = True
                    self.eval_js("document.body.classList.add('mini-mode');")
                else:
                    self.window.min_size = (480, 560)
                    self.window.resize(520, 720)
                    self.window.on_top = False
                    self.eval_js("document.body.classList.remove('mini-mode');")
            except Exception as e:
                logger.debug("_apply_window_mode fallback failed: %s", e)

    def start_in_app_update(self, download_url=None):
        if getattr(self, '_is_updating', False):
            return {"status": "busy", "message": "Đang trong quá trình cập nhật..."}
        self._is_updating = True
        threading.Thread(target=self._run_in_app_update, args=(download_url,), daemon=True).start()
        return {"status": "started"}

    def _run_in_app_update(self, download_url=None):
        try:
            target_url = download_url
            if not target_url or not str(target_url).startswith("http"):
                res = check_github_update()
                target_url = res.get("download_url")

            if not target_url or not str(target_url).startswith("http"):
                raise ValueError("Không tìm thấy gói tải về (.zip) hợp lệ cho bản cập nhật này.")

            temp_root = os.path.join(tempfile.gettempdir(), "focus_flow_inapp_update")
            if os.path.exists(temp_root):
                shutil.rmtree(temp_root, ignore_errors=True)
            os.makedirs(temp_root, exist_ok=True)
            zip_path = os.path.join(temp_root, "update.zip")

            req = urllib.request.Request(target_url, headers={
                "User-Agent": f"FocusFlow-App/{APP_VERSION}",
                "Accept": "*/*"
            })

            with urllib.request.urlopen(req, timeout=30) as resp:
                content_len_hdr = resp.headers.get('Content-Length')
                total_size = int(content_len_hdr) if content_len_hdr and content_len_hdr.isdigit() else 0
                downloaded = 0
                chunk_size = 65536
                last_ui_update = 0.0

                with open(zip_path, 'wb') as f:
                    while True:
                        chunk = resp.read(chunk_size)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        now = time.monotonic()
                        pct = (downloaded / total_size) * 100.0 if total_size > 0 else 50.0

                        if now - last_ui_update > 0.08:
                            last_ui_update = now
                            mb_down = downloaded / (1024 * 1024)
                            mb_total = total_size / (1024 * 1024) if total_size > 0 else 0
                            self.eval_js(
                                f"window.onUpdateProgress && window.onUpdateProgress({pct:.1f}, {mb_down:.1f}, {mb_total:.1f}, 'Đang tải bản cập nhật...');"
                            )

            mb_down = downloaded / (1024 * 1024)
            self.eval_js(
                f"window.onUpdateProgress && window.onUpdateProgress(100.0, {mb_down:.1f}, {mb_down:.1f}, 'Đang giải nén tập tin...');"
            )

            extract_dir = os.path.join(temp_root, "extracted")
            os.makedirs(extract_dir, exist_ok=True)
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)

            payload_dir = None
            if os.path.exists(os.path.join(extract_dir, "Focus Flow.exe")):
                payload_dir = extract_dir
            else:
                for root, _dirs, files in os.walk(extract_dir):
                    if "Focus Flow.exe" in files:
                        payload_dir = root
                        break

            if not payload_dir or not os.path.exists(os.path.join(payload_dir, "Focus Flow.exe")):
                raise ValueError("Gói cập nhật không hợp lệ: thiếu tập tin Focus Flow.exe.")

            if getattr(sys, 'frozen', False):
                app_dir = os.path.dirname(sys.executable)
                exe_name = os.path.basename(sys.executable)
            else:
                app_dir = os.path.dirname(os.path.abspath(__file__))
                exe_name = "Focus Flow.exe"

            current_pid = os.getpid()
            ps1_path = os.path.join(tempfile.gettempdir(), f"focus_flow_updater_{current_pid}.ps1")
            err_log_path = os.path.join(get_data_dir(), "logs", "updater_error.log")

            ps1_content = """$ErrorActionPreference = 'Stop'
$currentPid = [int]$env:FF_CURRENT_PID
$appDir = $env:FF_APP_DIR
$payloadDir = $env:FF_PAYLOAD_DIR
$exeName = $env:FF_EXE_NAME
$tempRoot = $env:FF_TEMP_ROOT
$scriptPath = $env:FF_SCRIPT_PATH
$errLog = $env:FF_ERR_LOG

try {
    # Wait for main Focus Flow process to exit
    for ($i = 0; $i -lt 40; $i++) {
        $p = Get-Process -Id $currentPid -ErrorAction SilentlyContinue
        if (-not $p) { break }
        Start-Sleep -Milliseconds 500
    }

    # Wait for child msedgewebview2.exe processes spawned by currentPid to release file locks
    for ($i = 0; $i -lt 20; $i++) {
        $children = @(Get-CimInstance Win32_Process -Filter "Name='msedgewebview2.exe'" -ErrorAction SilentlyContinue |
            Where-Object { $_.ParentProcessId -eq $currentPid })
        if ($children.Count -eq 0) { break }
        Start-Sleep -Milliseconds 500
    }
    Start-Sleep -Milliseconds 500

    # Preserve legacy config.json in appDir if present
    $backupDir = Join-Path $env:TEMP ("focus_flow_backup_" + $currentPid)
    $legacyCfg = Join-Path $appDir "config.json"
    if (Test-Path $legacyCfg) {
        New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
        Copy-Item -Path $legacyCfg -Destination (Join-Path $backupDir "config.json") -Force
    }

    # Copy payload and fail loudly if permissions or file locks prevent replacement
    Get-ChildItem -Path $payloadDir -Force | ForEach-Object {
        $dest = Join-Path $appDir $_.Name
        Copy-Item -Path $_.FullName -Destination $dest -Recurse -Force -ErrorAction Stop
    }

    if (Test-Path (Join-Path $backupDir "config.json")) {
        Copy-Item -Path (Join-Path $backupDir "config.json") -Destination $legacyCfg -Force
        Remove-Item -Path $backupDir -Recurse -Force -ErrorAction SilentlyContinue
    }

    $targetExe = Join-Path $appDir $exeName
    if (-not (Test-Path $targetExe)) {
        throw "Không tìm thấy $targetExe sau khi chép gói cập nhật."
    }

    Get-ChildItem -Path $appDir -Recurse -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue

    Start-Process -FilePath $targetExe -WorkingDirectory $appDir
}
catch {
    $msg = "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] Update failed: $($_.Exception.Message)"
    try {
        $logParent = Split-Path -Parent $errLog
        if ($logParent -and -not (Test-Path $logParent)) {
            New-Item -ItemType Directory -Path $logParent -Force | Out-Null
        }
        Add-Content -Path $errLog -Value $msg -Encoding UTF8
    } catch {}
    exit 1
}
finally {
    if ($tempRoot -and (Test-Path $tempRoot)) {
        Remove-Item -Path $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
    if ($scriptPath -and (Test-Path $scriptPath)) {
        Remove-Item -Path $scriptPath -Force -ErrorAction SilentlyContinue
    }
}
"""
            with open(ps1_path, "w", encoding="utf-8-sig") as f:
                f.write(ps1_content)

            # Flush daily stats & checklist BEFORE exiting (F-12)
            self._flush_runtime_state()

            self.eval_js(
                "window.onUpdateProgress && window.onUpdateProgress(100.0, 0, 0, 'Cập nhật thành công! Đang khởi động lại...');"
            )
            time.sleep(0.7)

            env_copy = os.environ.copy()
            env_copy["FF_CURRENT_PID"] = str(current_pid)
            env_copy["FF_APP_DIR"] = app_dir
            env_copy["FF_PAYLOAD_DIR"] = payload_dir
            env_copy["FF_EXE_NAME"] = exe_name
            env_copy["FF_TEMP_ROOT"] = temp_root
            env_copy["FF_SCRIPT_PATH"] = ps1_path
            env_copy["FF_ERR_LOG"] = err_log_path

            creation_flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
            subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1_path],
                env=env_copy,
                creationflags=creation_flags,
                close_fds=True,
            )

            self.is_running = False
            self._stop_hotkey_listener()
            release_single_instance()
            os._exit(0)

        except Exception as e:
            self._is_updating = False
            logger.exception("In-app update failed")
            self.eval_js(f"window.onUpdateError && window.onUpdateError({json.dumps(str(e))});")

    def resolve_idle_return(self, action="keep"):
        ded = 0
        start_mon = False
        cur_mode = "study"
        with self._state_lock:
            cur_mode = self.app_mode
            ded = max(0, int(self._idle_flagged_pre_sec or 0))
            if action == "deduct" and ded > 0:
                self.remaining_seconds = min(self.total_target_seconds, self.remaining_seconds + ded)
                self._phase_rem_float = float(self.remaining_seconds)

            self._idle_pending = False
            self._idle_modal_shown = False
            self._idle_flagged_pre_sec = 0
            self._locked_streak_sec = 0

            if action in ("keep", "deduct"):
                self.state = STATE_FOCUS
                self.prev_state = STATE_FOCUS
                self._last_mono = time.monotonic()
                self._last_wall = time.time()
                start_mon = (cur_mode == "study")
            else:
                self.state = STATE_PAUSED

        if action == "deduct" and ded > 0 and cur_mode == "study":
            tick_info = self.checklist.deduct_active_time(ded)
            self.distraction_monitor.adjust_idle_seconds(ded)
            self.persist_checklist_state()
            if tick_info:
                self.eval_js(
                    f"window.updateTaskTimes && window.updateTaskTimes({json.dumps(tick_info)});"
                )

        self.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(false);")
        if start_mon:
            self.distraction_monitor.start_monitoring()
        self.sync_timer_to_js()

    def _flush_runtime_state(self):
        """Flushes checklist and distraction monitor daily stats safely."""
        try:
            self.persist_checklist_state()
        except Exception as e:
            logger.debug("persist_checklist_state during flush failed: %s", e)
        try:
            if hasattr(self.distraction_monitor, "save_daily_stats"):
                self.distraction_monitor.save_daily_stats()
        except Exception as e:
            logger.debug("distraction_monitor.save_daily_stats during flush failed: %s", e)

    def quit_app(self):
        """Forcefully exits the application (from System Tray or explicit quit)."""
        with self._state_lock:
            if (
                self.state == STATE_BREAK
                and bool(self.config.get("hardcore_mode", False))
                and self.enforcement_mode != "lock"
            ):
                return "in_break"
            self._force_quit = True
        self.on_close()
        return "ok"

    def on_close(self):
        with self._state_lock:
            if self._closing:
                return
            self._closing = True

        self.is_running = False
        self._break_watchdog_gen += 1
        self._break_watchdog_stop.set()

        self._flush_runtime_state()

        try:
            self.distraction_monitor.stop_monitoring()
        except Exception as e:
            logger.debug("stop_monitoring on close failed: %s", e)

        self._stop_hotkey_listener()

        def _cleanup_ui(_nf):
            self._close_secondary_blackout_forms_on_ui()
            self._dispose_system_tray_on_ui()

        if not self._run_on_ui_thread(_cleanup_ui):
            self._dispose_system_tray_on_ui()

        destroy_app_icon()
        release_single_instance()

        try:
            if self.window:
                self.window.destroy()
        except Exception as e:
            logger.debug("window.destroy() failed: %s", e)


class Api:
    """JS Bridge Interface exposed to Webview (window.pywebview.api)"""

    def __init__(self, app: PomodoroApp):
        self._app = app

    def start_timer(self):
        self._app.start_timer()

    def toggle_pause(self):
        self._app.toggle_pause()

    def reset_timer(self):
        self._app.reset_timer()

    def skip_phase(self):
        self._app.skip_phase()

    def skip_session(self):
        self._app.skip_phase()

    def add_task(self, text):
        self._app.checklist.add_task(text)
        self._app.sync_tasks_to_js()

    def delete_task(self, idx):
        self._app.checklist.delete_task(int(idx))
        self._app.sync_tasks_to_js()

    def delete_task_by_id(self, task_id):
        self._app.checklist.delete_task_by_id(str(task_id))
        self._app.sync_tasks_to_js()

    def update_task_text(self, idx, text):
        self._app.checklist.update_task_text(int(idx), text)
        self._app.sync_tasks_to_js()

    def update_task_text_by_id(self, task_id, text):
        self._app.checklist.update_task_text_by_id(str(task_id), text)
        self._app.sync_tasks_to_js()

    def toggle_task(self, idx):
        self._app.checklist.toggle_task(int(idx))
        self._app.sync_tasks_to_js()

    def toggle_task_by_id(self, task_id):
        self._app.checklist.toggle_task_by_id(str(task_id))
        self._app.sync_tasks_to_js()

    def clear_all_tasks(self):
        self._app.checklist.clear_all()
        self._app.sync_tasks_to_js()

    def load_tasks_preset(self, preset_name):
        self._app.checklist.load_preset(preset_name)
        self._app.sync_tasks_to_js()

    def set_active_task(self, idx):
        if self._app.checklist.set_active_task(int(idx)):
            self._app.persist_checklist_state()
        return "ok"

    def set_active_task_by_id(self, task_id):
        if self._app.checklist.set_active_task_by_id(str(task_id)):
            self._app.persist_checklist_state()
        return "ok"

    def save_custom_goal_preset(self, name):
        clean_name = str(name or "").strip()
        task_texts = [t["text"] for t in self._app.checklist.tasks if str(t.get("text", "")).strip()]
        if not clean_name or not task_texts:
            return self._app.config.get("custom_goal_presets", [])

        def _mut(cfg):
            presets = list(cfg.get("custom_goal_presets", []) or [])
            presets = [p for p in presets if p.get("name") != clean_name]
            presets.insert(0, {"name": clean_name, "tasks": task_texts})
            cfg["custom_goal_presets"] = presets[:12]

        updated = update_config(_mut)
        with self._app._state_lock:
            self._app.config = updated
        return updated.get("custom_goal_presets", [])

    def delete_custom_goal_preset(self, idx):
        i = int(idx)

        def _mut(cfg):
            presets = list(cfg.get("custom_goal_presets", []) or [])
            if 0 <= i < len(presets):
                presets.pop(i)
            cfg["custom_goal_presets"] = presets

        updated = update_config(_mut)
        with self._app._state_lock:
            self._app.config = updated
        return updated.get("custom_goal_presets", [])

    def apply_custom_goal_preset(self, idx):
        presets = self._app.config.get("custom_goal_presets", []) or []
        i = int(idx)
        if 0 <= i < len(presets):
            self._app.checklist.load_custom_tasks(presets[i].get("tasks", []))
            self._app.sync_tasks_to_js()
            return "ok"
        return "not_found"

    def get_date_analytics(self, date_key):
        return self._app.distraction_monitor.get_date_report(str(date_key))

    def resolve_idle_return(self, action="keep"):
        self._app.resolve_idle_return(str(action or "keep"))
        return "ok"

    def save_quick_dump(self, text):
        self._app.brain_dump.add_note(text, note_type="manual")
        self._app.sync_parking_to_js()

    def toggle_parking_resolved(self, idx):
        self._app.brain_dump.toggle_resolved(int(idx))
        self._app.sync_parking_to_js()

    def toggle_parking_resolved_by_id(self, note_id):
        self._app.brain_dump.toggle_resolved_by_id(str(note_id))
        self._app.sync_parking_to_js()

    def delete_parking_note(self, idx):
        self._app.brain_dump.delete_note(int(idx))
        self._app.sync_parking_to_js()

    def delete_parking_note_by_id(self, note_id):
        self._app.brain_dump.delete_note_by_id(str(note_id))
        self._app.sync_parking_to_js()

    def promote_parking_to_task(self, idx_or_id):
        text = self._app.brain_dump.pop_note_text(idx_or_id)
        if text:
            self._app.checklist.add_task(text)
            self._app.sync_tasks_to_js()
            self._app.sync_parking_to_js()
            return "ok"
        return "not_found"

    def clear_parking_lot(self):
        self._app.brain_dump.clear()
        self._app.sync_parking_to_js()

    def clear_resolved_parking(self):
        self._app.brain_dump.clear_resolved()
        self._app.sync_parking_to_js()

    def set_app_mode(self, mode):
        return self._app.set_app_mode(mode)

    def set_youtube_fb_study(self, enabled):
        self._app.distraction_monitor.set_youtube_fb_study_mode(bool(enabled))
        return "ok"

    def reclassify_usage_item(self, key, new_cat, scope="daily", session_num=None):
        self._app.distraction_monitor.reclassify_item(
            key, new_cat, scope=scope, session_num=session_num
        )
        return "ok"

    def friction_allow_as_study(self, mode="video"):
        if mode == "session":
            self._app.distraction_monitor.allow_session_youtube_study()
        else:
            self._app.distraction_monitor.allow_current_video_as_study()
        if self._app.current_distracted_hwnd:
            try:
                user32.SetForegroundWindow(self._app.current_distracted_hwnd)
            except Exception as e:
                logger.debug("SetForegroundWindow in friction_allow_as_study failed: %s", e)
        self._app.eval_js("window.hideFrictionBarrier && window.hideFrictionBarrier();")
        if mode == "session":
            self._app.eval_js("window.syncYoutubeStudyBtn && window.syncYoutubeStudyBtn(true);")

    def set_custom_study_keywords(self, keywords_str):
        self._app.distraction_monitor.set_custom_study_keywords(keywords_str)
        kw_list = list(self._app.distraction_monitor.custom_study_keywords)
        self._app._persist_config_fields({"custom_study_keywords": kw_list})
        return kw_list

    def set_target_sessions(self, target):
        t_val = int(target)
        with self._app._state_lock:
            self._app.target_sessions_val = t_val
        self._app._persist_config_fields({"target_sessions": t_val})
        self._app.sync_timer_to_js()

    def get_purity_report(self):
        total_mins = max(1, self._app.total_target_seconds // 60)
        return self._app.distraction_monitor.get_purity_stats(total_mins)

    def get_analytics_bundle(self):
        with self._app._state_lock:
            total_mins = max(1, self._app.total_target_seconds // 60)
            cur_mode = self._app.app_mode
            is_active = (self._app.state == STATE_FOCUS and cur_mode == "study")
            sess_num = self._app.current_session
        tasks_breakdown = (
            self._app.checklist.get_session_tasks_breakdown()
            if cur_mode == "study"
            else []
        )
        return self._app.distraction_monitor.get_analytics_bundle(
            session_num=sess_num,
            is_focus_active=is_active,
            total_focus_minutes=total_mins,
            current_tasks_breakdown=tasks_breakdown
        )

    def set_custom_timer(self, minutes, mode=None):
        return self._app.set_custom_timer(int(minutes), mode)

    def apply_preset(self, focus_min, break_min):
        with self._app._state_lock:
            if self._app.state == STATE_BREAK:
                return "in_break"
        f_min = max(1, int(focus_min))
        b_min = max(1, int(break_min))
        self._app._persist_config_fields({
            "focus_minutes": f_min,
            "break_minutes": b_min,
        })
        should_reset = False
        with self._app._state_lock:
            if self._app.app_mode != "eyecare":
                self._app.app_mode = "study"
                self._app.focus_duration = f_min * 60
                self._app.break_duration = b_min * 60
                self._app.distraction_monitor.barrier_enabled = bool(
                    self._app.config.get("friction_barrier_enabled", True)
                )
                self._app._reflection_pending = False
                self._app._eyecare_accumulated_sec = 0
                self._app._eyecare_last_total_sec = 0
                self._app._idle_pending = False
                self._app._idle_modal_shown = False
                self._app._idle_flagged_pre_sec = 0
                self._app._locked_streak_sec = 0
                self._app.state = STATE_IDLE
                self._app.prev_state = STATE_IDLE
                self._app.remaining_seconds = self._app.focus_duration
                self._app.total_target_seconds = self._app.focus_duration
                self._app._phase_rem_float = float(self._app.focus_duration)
                self._app._last_mono = time.monotonic()
                self._app._last_wall = time.time()
                should_reset = True

        if should_reset:
            self._app.distraction_monitor.stop_monitoring()
            self._app.distraction_monitor.reset_current_session()
            self._app.checklist.reset_session_times()
            self._app.persist_checklist_state()
            self._app.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(false);")
            self._app.eval_js("window.closeAllTransitionModals && window.closeAllTransitionModals();")
            self._app.sync_timer_to_js()
        return "ok"

    def apply_eyecare_preset(self, focus_min, break_min):
        with self._app._state_lock:
            if self._app.state == STATE_BREAK:
                return "in_break"
        f_min = max(1, int(focus_min))
        b_min = max(1, int(break_min))
        self._app._persist_config_fields({
            "eyecare_focus_minutes": f_min,
            "eyecare_break_minutes": b_min,
        })
        should_reset_view = False
        with self._app._state_lock:
            self._app.eyecare_focus_duration = f_min * 60
            self._app.eyecare_break_duration = b_min * 60
            if self._app.app_mode == "eyecare":
                self._app.focus_duration = self._app.eyecare_focus_duration
                self._app.break_duration = self._app.eyecare_break_duration
                self._app._reflection_pending = False
                self._app._idle_pending = False
                self._app._idle_modal_shown = False
                self._app._idle_flagged_pre_sec = 0
                self._app._locked_streak_sec = 0
                self._app.state = STATE_IDLE
                self._app.prev_state = STATE_IDLE
                self._app.remaining_seconds = self._app.eyecare_focus_duration
                self._app.total_target_seconds = self._app.eyecare_focus_duration
                self._app._phase_rem_float = float(self._app.eyecare_focus_duration)
                self._app._last_mono = time.monotonic()
                self._app._last_wall = time.time()
                should_reset_view = True

        if should_reset_view:
            self._app.distraction_monitor.stop_monitoring()
            self._app.distraction_monitor.reset_current_session()
            self._app.checklist.reset_session_times()
            self._app.persist_checklist_state()
            self._app.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(false);")
            self._app.eval_js("window.closeAllTransitionModals && window.closeAllTransitionModals();")
            self._app.sync_timer_to_js()
        return "ok"

    def set_enforcement_mode(self, mode):
        normalized = "screen_off" if mode in ("screen_off", "turnoff") else str(mode or "overlay")
        with self._app._state_lock:
            self._app.enforcement_mode = normalized
        self._app._persist_config_fields({"enforcement_mode": normalized})
        return "ok"

    def set_feature_toggle(self, key, is_enabled):
        val = bool(is_enabled)
        k = str(key)
        if k == "start_with_windows":
            ok = set_windows_startup(val)
            actual = bool(is_windows_startup_enabled()) if ok else bool(is_windows_startup_enabled())
            self._app._persist_config_fields({"start_with_windows": actual})
            return "ok" if ok else "failed"

        self._app._persist_config_fields({k: val})
        if k == "friction_barrier_enabled":
            with self._app._state_lock:
                self._app.distraction_monitor.barrier_enabled = (
                    val if self._app.app_mode == "study" else False
                )
        elif k == "sound_enabled":
            set_sound_enabled(val)
        elif k == "global_hotkeys_enabled":
            if val:
                self._app._start_hotkey_listener()
            else:
                self._app._stop_hotkey_listener()
        return "ok"

    def toggle_feature_config(self, key, is_enabled):
        return self.set_feature_toggle(key, is_enabled)

    def set_lofi_settings(self, track=None, volume=None):
        fields = {}
        if track is not None:
            fields["lofi_track"] = str(track)
        if volume is not None:
            fields["lofi_volume"] = max(0, min(100, int(volume)))
        if fields:
            self._app._persist_config_fields(fields)
        return "ok"

    def set_barrier_grace_seconds(self, seconds):
        sec = max(1, min(60, int(seconds or 5)))
        self._app._persist_config_fields({"barrier_grace_seconds": sec})
        if hasattr(self._app.distraction_monitor, "set_barrier_grace_seconds"):
            self._app.distraction_monitor.set_barrier_grace_seconds(sec)
        return "ok"

    def toggle_mini_mode(self):
        return self._app.toggle_mini_mode()

    def restore_full_window(self):
        self._app.restore_full_window()

    def minimize_app(self):
        if self._app.window:
            self._app.window.minimize()

    def close_app(self):
        with self._app._state_lock:
            in_hardcore_break = (
                self._app.state == STATE_BREAK
                and bool(self._app.config.get("hardcore_mode", False))
                and self._app.enforcement_mode != "lock"
            )
            minimize_to_tray = bool(self._app.config.get("minimize_to_tray", True))

        if in_hardcore_break:
            return "in_break"

        if minimize_to_tray and self._app._tray_icon is not None:
            if self._app._hide_window_to_tray():
                return "minimized_to_tray"

        self._app._force_quit = True
        self._app.on_close()
        return "closed"

    def quit_app(self):
        return self._app.quit_app()

    def start_next_session_early(self):
        self._app._on_break_finished(auto_start=False)

    def submit_reflection(self, rating, note_text=""):
        try:
            self._app.distraction_monitor.save_session_reflection(
                self._app._last_finished_session_num,
                rating,
                note_text,
            )
        except Exception as e:
            logger.debug("save_session_reflection failed: %s", e)
        self._app.enter_break_mode()

    def enter_break_mode(self):
        self._app.enter_break_mode()
        return "ok"

    def extend_eyecare_work(self, minutes=5):
        m = max(1, int(minutes or 5))
        with self._app._state_lock:
            if self._app.app_mode != "eyecare":
                return "not_eyecare"
            prev_elapsed = int(getattr(self._app, "_eyecare_last_total_sec", 0) or 0)
            if prev_elapsed <= 0:
                prev_elapsed = max(0, int(self._app.total_target_seconds or 0))
            self._app._eyecare_accumulated_sec = prev_elapsed
            self._app._eyecare_last_total_sec = 0
            self._app._reflection_pending = False
            self._app._idle_pending = False
            self._app._idle_modal_shown = False
            self._app._idle_flagged_pre_sec = 0
            self._app._locked_streak_sec = 0
            self._app.state = STATE_FOCUS
            self._app.prev_state = STATE_FOCUS
            self._app.remaining_seconds = m * 60
            self._app.total_target_seconds = m * 60
            self._app._phase_rem_float = float(m * 60)
            self._app._last_mono = time.monotonic()
            self._app._last_wall = time.time()

        self._app.eval_js("window.setIdleMiniStatus && window.setIdleMiniStatus(false);")
        self._app.eval_js("window.closeAllTransitionModals && window.closeAllTransitionModals();")
        self._app.sync_timer_to_js()
        return "ok"

    def extend_current_focus(self, minutes=5):
        m = max(1, int(minutes or 5))
        updated = False
        with self._app._state_lock:
            if self._app.state in (STATE_FOCUS, STATE_PAUSED) and not self._app._reflection_pending:
                add_sec = m * 60
                self._app.remaining_seconds += add_sec
                self._app.total_target_seconds += add_sec
                self._app._phase_rem_float += float(add_sec)
                updated = True
        if updated:
            self._app.sync_timer_to_js()
            return "ok"
        return "not_active"

    def add_break_time(self, minutes=5):
        """Adds extra minutes to the current break."""
        m = max(1, int(minutes or 5))
        updated = False
        with self._app._state_lock:
            if self._app.state == STATE_BREAK:
                add_sec = m * 60
                self._app.remaining_seconds += add_sec
                self._app.total_target_seconds += add_sec
                self._app._phase_rem_float += float(add_sec)
                updated = True
        if updated:
            self._app.sync_timer_to_js()
            return "ok"
        return "not_in_break"

    def friction_back_to_study(self):
        if self._app.current_distracted_hwnd:
            try:
                user32.ShowWindow(self._app.current_distracted_hwnd, 6)  # SW_MINIMIZE
            except Exception as e:
                logger.debug("SW_MINIMIZE in friction_back_to_study failed: %s", e)
        self._app.eval_js("window.hideFrictionBarrier && window.hideFrictionBarrier();")
        self._app.set_mini_mode(True)

    def friction_allow_distraction(self, minutes=2):
        mins = max(1, min(60, int(minutes or 2)))
        if self._app.current_distracted_hwnd:
            self._app.distraction_monitor.snooze_hwnd(
                self._app.current_distracted_hwnd,
                duration_seconds=mins * 60
            )
            try:
                user32.SetForegroundWindow(self._app.current_distracted_hwnd)
            except Exception as e:
                logger.debug("SetForegroundWindow in friction_allow_distraction failed: %s", e)
        self._app.eval_js("window.hideFrictionBarrier && window.hideFrictionBarrier();")
        self._app.set_mini_mode(True)

    def set_sound_volume(self, vol):
        v = max(0, min(100, int(vol)))
        self._app._persist_config_fields({"sound_volume": v})
        set_sound_volume(v)
        return "ok"

    def test_sound(self):
        with self._app._state_lock:
            enabled = bool(self._app.config.get("sound_enabled", True))
            vol_raw = self._app.config.get("sound_volume", 80)
            vol = int(vol_raw if vol_raw is not None else 80)
        if not enabled or vol <= 0:
            return "muted"
        play_focus_sound()
        return "ok"

    def get_daily_history(self):
        return self._app.config.get("daily_history", {})

    def check_for_updates(self):
        return check_github_update()

    def start_in_app_update(self, download_url=None):
        return self._app.start_in_app_update(download_url)

    def open_external_url(self, url):
        if url and (url.startswith("https://") or url.startswith("http://")):
            try:
                webbrowser.open(url)
                return "ok"
            except Exception as e:
                logger.debug("open_external_url failed: %s", e)
                return str(e)
        return "invalid_url"

    def get_app_version(self):
        return f"v{APP_VERSION.lstrip('v')}"


def main():
    manage_single_instance()
    app = PomodoroApp()
    api = Api(app)

    html_path = os.path.join(get_resource_dir(), "web", "index.html")

    window = webview.create_window(
        title=APP_TITLE,
        url=html_path,
        js_api=api,
        width=520,
        height=720,
        resizable=True,
        min_size=(480, 560),
        frameless=True,
        easy_drag=True,
        shadow=True,
        background_color='#090a0f',
        text_select=True
    )

    app.attach_window(window)
    webview.start(debug=False)
    app.on_close()


if __name__ == "__main__":
    main()
