import ctypes
from ctypes import wintypes
import os
import sys
import threading
import time
import winreg

if __package__:
    from .config_manager import get_app_dir
    from .logger import get_logger
else:
    from config_manager import get_app_dir
    from logger import get_logger

_logger = get_logger("focus_flow.system")

WM_SYSCOMMAND = 0x0112
SC_MONITORPOWER = 0xF170
MONITOR_OFF = 2
MONITOR_ON = -1
MOUSEEVENTF_MOVE = 0x0001
SMTO_ABORTIFHUNG = 0x0002

_RUN_SUBKEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_STARTUP_VALUE_NAME = "FocusFlow"

try:
    _user32 = ctypes.windll.user32
    _user32.GetDesktopWindow.argtypes = []
    _user32.GetDesktopWindow.restype = wintypes.HWND

    _user32.SendMessageTimeoutW.argtypes = [
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
        wintypes.UINT,
        wintypes.UINT,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    _user32.SendMessageTimeoutW.restype = ctypes.c_ssize_t

    _user32.PostMessageW.argtypes = [
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    ]
    _user32.PostMessageW.restype = wintypes.BOOL

    _user32.mouse_event.argtypes = [
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_size_t,
    ]
    _user32.mouse_event.restype = None

    _user32.LockWorkStation.argtypes = []
    _user32.LockWorkStation.restype = wintypes.BOOL
except Exception as exc:
    _user32 = None
    _logger.debug("Win32 user32 setup failed: %s", exc)


def turn_off_monitor(hwnd=None) -> bool:
    """Turns off the computer monitor display signal safely without blocking."""
    def _do_turn_off():
        if _user32 is None:
            return
        target_hwnd = None
        try:
            target_hwnd = int(hwnd) if hwnd else _user32.GetDesktopWindow()
        except Exception:
            target_hwnd = _user32.GetDesktopWindow()
        if not target_hwnd:
            return
        try:
            res = ctypes.c_size_t(0)
            _user32.SendMessageTimeoutW(
                target_hwnd,
                WM_SYSCOMMAND,
                SC_MONITORPOWER,
                MONITOR_OFF,
                SMTO_ABORTIFHUNG,
                1000,
                ctypes.byref(res),
            )
        except Exception as exc:
            _logger.debug("SendMessageTimeoutW turn_off_monitor failed: %s", exc)
            try:
                _user32.PostMessageW(target_hwnd, WM_SYSCOMMAND, SC_MONITORPOWER, MONITOR_OFF)
            except Exception as post_exc:
                _logger.debug("PostMessageW turn_off_monitor failed: %s", post_exc)

    threading.Thread(target=_do_turn_off, daemon=True).start()
    return True


def wake_up_monitor() -> bool:
    """Simulates a subtle mouse movement to wake up the screen without blocking."""
    def _do_wake():
        if _user32 is None:
            return
        try:
            _user32.mouse_event(MOUSEEVENTF_MOVE, 1, 0, 0, 0)
            time.sleep(0.05)
            _user32.mouse_event(MOUSEEVENTF_MOVE, ctypes.c_uint32(-1).value, 0, 0, 0)
        except Exception as exc:
            _logger.debug("wake_up_monitor failed: %s", exc)

    threading.Thread(target=_do_wake, daemon=True).start()
    return True


def lock_workstation() -> bool:
    """Locks the Windows workstation (equivalent to Win + L)."""
    if _user32 is None:
        return False
    try:
        return bool(_user32.LockWorkStation())
    except Exception as exc:
        _logger.exception("Error locking workstation: %s", exc)
        return False


def _build_startup_command(exe_path: str = None) -> str:
    if exe_path:
        clean = str(exe_path).strip()
        if clean.startswith('"') and clean.endswith('"'):
            return clean
        return f'"{clean}"'
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    main_py = os.path.join(get_app_dir(), "main.py")
    py_dir = os.path.dirname(sys.executable)
    pythonw = os.path.join(py_dir, "pythonw.exe")
    runner = pythonw if os.path.isfile(pythonw) else sys.executable
    return f'"{runner}" "{main_py}"'


def set_windows_startup(enabled: bool, exe_path: str = None) -> bool:
    """Enables or disables launching FocusFlow at Windows logon via HKCU Run."""
    try:
        if enabled:
            cmd = _build_startup_command(exe_path)
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER, _RUN_SUBKEY, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.SetValueEx(key, _STARTUP_VALUE_NAME, 0, winreg.REG_SZ, cmd)
            return True

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, _RUN_SUBKEY, 0, winreg.KEY_SET_VALUE
            ) as key:
                try:
                    winreg.DeleteValue(key, _STARTUP_VALUE_NAME)
                except FileNotFoundError:
                    pass
        except FileNotFoundError:
            pass
        return True
    except Exception as exc:
        _logger.exception("Failed to set Windows startup (%s): %s", enabled, exc)
        return False


def is_windows_startup_enabled() -> bool:
    """Returns True if FocusFlow startup entry is registered in HKCU Run."""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _RUN_SUBKEY, 0, winreg.KEY_READ
        ) as key:
            val, _ = winreg.QueryValueEx(key, _STARTUP_VALUE_NAME)
            return bool(str(val or "").strip())
    except FileNotFoundError:
        return False
    except Exception as exc:
        _logger.debug("Failed to query Windows startup status: %s", exc)
        return False
