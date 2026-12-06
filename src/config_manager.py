import copy
import json
import logging
import os
import shutil
import sys
import threading
import time
import uuid

_CONFIG_LOCK = threading.RLock()
_MIGRATION_LOCK = threading.Lock()

DEFAULT_CONFIG = {
    "focus_minutes": 50,
    "break_minutes": 10,
    "eyecare_focus_minutes": 50,
    "eyecare_break_minutes": 10,
    "enforcement_mode": "overlay",
    "hardcore_mode": False,
    "sound_enabled": True,
    "sound_volume": 80,
    "lofi_volume": 35,
    "lofi_track": "none",
    "auto_loop": False,
    "target_sessions": 3,
    "friction_barrier_enabled": True,
    "barrier_grace_seconds": 5,
    "barrier_auto_focus": True,
    "reflection_enabled": False,
    "idle_detection_enabled": True,
    "eye_care_enabled": True,
    "halfway_nudge_enabled": True,
    "wrapup_nudge_enabled": True,
    "minimize_to_tray": True,
    "start_with_windows": False,
    "global_hotkeys_enabled": True,
    "custom_study_keywords": [],
    "custom_goal_presets": [],
    "checklist_tasks": [],
    "active_task_index": 0,
    "brain_dump_notes": [],
    "completed_sessions": 0,
    "total_focus_minutes": 0,
    "daily_history": {},
    "daily_usage": {},
}


def _get_logger():
    try:
        if __package__:
            from .logger import get_logger
        else:
            from logger import get_logger
        return get_logger("focus_flow.config")
    except Exception:
        return logging.getLogger("focus_flow.config")


def _project_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_resource_dir() -> str:
    """Returns read-only resource root (PyInstaller _MEIPASS or project root)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return _project_root()


def get_app_dir() -> str:
    """Returns directory containing executable (frozen) or project root (dev)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return _project_root()


def get_data_dir() -> str:
    """Returns writable app data directory and performs one-time legacy config migration."""
    env_dir = (os.environ.get("FOCUS_FLOW_DATA_DIR") or "").strip()
    if env_dir:
        data_dir = os.path.abspath(env_dir)
    else:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        data_dir = os.path.abspath(os.path.join(base, "FocusFlow"))

    os.makedirs(data_dir, exist_ok=True)

    target_cfg = os.path.join(data_dir, "config.json")
    legacy_cfg = os.path.join(get_app_dir(), "config.json")
    if os.path.abspath(legacy_cfg) != os.path.abspath(target_cfg):
        with _MIGRATION_LOCK:
            if not os.path.exists(target_cfg) and os.path.isfile(legacy_cfg):
                try:
                    shutil.copy2(legacy_cfg, target_cfg)
                except Exception as exc:
                    _get_logger().warning("Failed to migrate legacy config.json: %s", exc)

    return data_dir


def get_config_file() -> str:
    """Returns the active path to config.json."""
    return os.path.join(get_data_dir(), "config.json")


def _validate_and_merge_config(raw_data) -> dict:
    merged = copy.deepcopy(DEFAULT_CONFIG)
    if not isinstance(raw_data, dict):
        return merged

    merged.update(raw_data)

    for key, default_val in DEFAULT_CONFIG.items():
        val = merged.get(key)
        if isinstance(default_val, dict):
            if not isinstance(val, dict):
                merged[key] = copy.deepcopy(default_val)
        elif isinstance(default_val, list):
            if not isinstance(val, list):
                merged[key] = copy.deepcopy(default_val)
        elif isinstance(default_val, bool):
            if not isinstance(val, bool):
                merged[key] = default_val if val is None else bool(val)
        elif isinstance(default_val, int):
            if isinstance(val, bool) or val is None:
                merged[key] = default_val
            else:
                try:
                    merged[key] = int(val)
                except (TypeError, ValueError):
                    merged[key] = default_val
        elif isinstance(default_val, str):
            if not isinstance(val, str):
                merged[key] = default_val

    if not merged.get("enforcement_mode"):
        merged["enforcement_mode"] = DEFAULT_CONFIG["enforcement_mode"]
    if not merged.get("lofi_track"):
        merged["lofi_track"] = DEFAULT_CONFIG["lofi_track"]

    return merged


def _read_json_dict(path: str):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise json.JSONDecodeError("Root config must be a JSON object", str(data), 0)
    return data


def _try_load_backup(config_path: str):
    bak_path = f"{config_path}.bak"
    if not os.path.isfile(bak_path):
        return None
    try:
        bak_data = _read_json_dict(bak_path)
        return _validate_and_merge_config(bak_data)
    except Exception as exc:
        _get_logger().warning("Failed to load backup config %s: %s", bak_path, exc)
        return None


def _load_config_unlocked() -> dict:
    config_path = get_config_file()
    if not os.path.exists(config_path):
        defaults = copy.deepcopy(DEFAULT_CONFIG)
        _write_config_unlocked(defaults)
        return defaults

    try:
        data = _read_json_dict(config_path)
        return _validate_and_merge_config(data)
    except json.JSONDecodeError as exc:
        logger = _get_logger()
        logger.error("Corrupt config JSON at %s: %s", config_path, exc)
        corrupt_path = f"{config_path}.corrupt.{int(time.time())}"
        try:
            shutil.copy2(config_path, corrupt_path)
        except Exception as copy_exc:
            logger.warning("Failed to back up corrupt config: %s", copy_exc)

        restored = _try_load_backup(config_path)
        if restored is not None:
            logger.info("Restored config from %s.bak", config_path)
            return restored
        return copy.deepcopy(DEFAULT_CONFIG)
    except (PermissionError, OSError) as exc:
        _get_logger().error("Transient I/O error reading config %s: %s", config_path, exc)
        return copy.deepcopy(DEFAULT_CONFIG)
    except Exception as exc:
        _get_logger().exception("Unexpected error reading config %s: %s", config_path, exc)
        return copy.deepcopy(DEFAULT_CONFIG)


def _is_valid_json_file(path: str) -> bool:
    try:
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            return False
        _read_json_dict(path)
        return True
    except Exception:
        return False


def _write_config_unlocked(cfg: dict) -> bool:
    config_path = get_config_file()
    parent_dir = os.path.dirname(config_path)
    snapshot = copy.deepcopy(cfg if isinstance(cfg, dict) else DEFAULT_CONFIG)
    temp_file = os.path.join(
        parent_dir,
        f".config.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex[:8]}.tmp",
    )

    try:
        os.makedirs(parent_dir, exist_ok=True)
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, indent=4, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())

        if _is_valid_json_file(config_path):
            bak_path = f"{config_path}.bak"
            try:
                shutil.copy2(config_path, bak_path)
            except Exception as bak_exc:
                _get_logger().warning("Could not refresh config.json.bak: %s", bak_exc)

        last_err = None
        for attempt in range(5):
            try:
                os.replace(temp_file, config_path)
                return True
            except (PermissionError, OSError) as exc:
                last_err = exc
                if attempt < 4:
                    time.sleep(0.03)
        raise last_err  # type: ignore[misc]
    except Exception as exc:
        _get_logger().error("Failed to save config atomically to %s: %s", config_path, exc)
        try:
            if os.path.exists(temp_file):
                os.remove(temp_file)
        except Exception:
            pass
        return False


def load_config() -> dict:
    """Thread-safe config load with type validation and corrupt/backup recovery."""
    with _CONFIG_LOCK:
        return _load_config_unlocked()


def save_config(cfg: dict) -> bool:
    """Thread-safe atomic config write with fsync, .bak backup, and retry."""
    with _CONFIG_LOCK:
        return _write_config_unlocked(cfg)


def update_config(mutator_fn) -> dict:
    """Holds _CONFIG_LOCK across load -> mutator_fn(cfg) -> atomic save."""
    with _CONFIG_LOCK:
        cfg = _load_config_unlocked()
        if callable(mutator_fn):
            res = mutator_fn(cfg)
            if isinstance(res, dict):
                cfg = res
        _write_config_unlocked(cfg)
        return copy.deepcopy(cfg)


ROOT_DIR = get_app_dir()
CONFIG_FILE = get_config_file()
