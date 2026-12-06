import logging
import os
import tempfile
import threading
from logging.handlers import RotatingFileHandler

if __package__:
    from .config_manager import get_data_dir
else:
    from config_manager import get_data_dir

_LOGGER_LOCK = threading.Lock()
_SHARED_HANDLER = None
_SHARED_LOG_PATH = None

_MAX_BYTES = 1_048_576
_BACKUP_COUNT = 3
_LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"


def _create_rotating_handler(log_path: str) -> RotatingFileHandler:
    log_dir = os.path.dirname(log_path)
    os.makedirs(log_dir, exist_ok=True)
    handler = RotatingFileHandler(
        log_path,
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
    )
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(logging.Formatter(_LOG_FORMAT))
    return handler


def _resolve_handler() -> logging.Handler:
    global _SHARED_HANDLER, _SHARED_LOG_PATH

    candidates = []
    try:
        candidates.append(os.path.join(get_data_dir(), "logs", "app.log"))
    except Exception:
        pass
    candidates.append(os.path.join(tempfile.gettempdir(), "FocusFlow", "logs", "app.log"))
    candidates.append(os.path.join(tempfile.gettempdir(), "focus_flow_app.log"))

    for path in candidates:
        abs_path = os.path.abspath(path)
        if _SHARED_HANDLER is not None and _SHARED_LOG_PATH == abs_path:
            return _SHARED_HANDLER
        try:
            new_handler = _create_rotating_handler(abs_path)
            if _SHARED_HANDLER is not None:
                try:
                    _SHARED_HANDLER.close()
                except Exception:
                    pass
            _SHARED_HANDLER = new_handler
            _SHARED_LOG_PATH = abs_path
            return _SHARED_HANDLER
        except Exception:
            continue

    return logging.NullHandler()


def get_logger(name: str = "focus_flow") -> logging.Logger:
    """Returns a configured logger writing to RotatingFileHandler without ever raising."""
    try:
        logger_name = str(name or "focus_flow")
        logger = logging.getLogger(logger_name)
        logger.setLevel(logging.DEBUG)
        logger.propagate = False

        with _LOGGER_LOCK:
            handler = _resolve_handler()
            if handler not in logger.handlers:
                # Remove stale RotatingFileHandlers if log path changed (e.g. in tests)
                for existing in list(logger.handlers):
                    if isinstance(existing, (RotatingFileHandler, logging.NullHandler)):
                        logger.removeHandler(existing)
                logger.addHandler(handler)
        return logger
    except Exception:
        fallback = logging.getLogger("focus_flow_fallback")
        if not fallback.handlers:
            fallback.addHandler(logging.NullHandler())
        return fallback
