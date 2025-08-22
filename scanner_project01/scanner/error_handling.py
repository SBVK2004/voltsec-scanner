import traceback
from datetime import datetime
from functools import wraps
from typing import Optional

from db_connect import get_db

def log_event(component: str, message: str, *, scan_id: Optional[str] = None, level: str = "info"):
    db = get_db()
    payload = {
        "log_id": f"log-{datetime.utcnow().timestamp()}",
        "scan_id": scan_id,
        "component": component,
        "level": level,
        "message": message,
        "timestamp": datetime.utcnow(),
    }
    db.logs.insert_one(payload)
    print(f"[{payload['timestamp']}] {level.upper()} {component}: {message}")

def log_error(component: str, message: str, *, scan_id: Optional[str] = None, exc: Optional[BaseException] = None):
    if exc:
        message = f"{message} | {exc.__class__.__name__}: {exc}"
    log_event(component, message, scan_id=scan_id, level="error")

def capture_errors(task_name: Optional[str] = None):
    
    def _decorator(fn):
        @wraps(fn)
        def _wrapped(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except Exception as e:
                tb = traceback.format_exc(limit=10)
                scan_id = kwargs.get("scan_id")
                log_error(task_name or fn.__name__, f"Unhandled exception: {tb}", scan_id=scan_id, exc=e)
                raise
        return _wrapped
    return _decorator
