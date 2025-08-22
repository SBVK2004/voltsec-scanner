import os
import uuid
from datetime import datetime
from celery import Celery
from pymongo import ReturnDocument
from dotenv import load_dotenv


from db_connect import get_db
from scanner.capacity_manager import check_capacity
from scanner.error_handling import log_event, log_error, capture_errors
from scanner.false_positive_rules import apply_false_positive_filters
from scanner.report_generator import generate_report
from scanner.scan_runner import run_scan_from_queue as run_scan
from scanner.yaml_scanner import analyze_yaml_config   


load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
REDIS_BACKEND = os.getenv("REDIS_BACKEND", "redis://localhost:6379/1")
REPORT_DIR = os.getenv("REPORT_DIR", "scanner/reports")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")


celery_app = Celery(
    "voltsec_scanner",
    broker=REDIS_URL,
    backend=REDIS_BACKEND,
)

is_windows = (os.name == "nt")

celery_app.conf.update(
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    broker_transport_options={"visibility_timeout": 3600},  # 1h
   
    worker_pool="solo" if is_windows else "prefork",
    worker_concurrency=1 if is_windows else 4,
)


def _safe_insert_scan_doc(doc: dict):
    """Insert scan doc into Mongo with error handling"""
    try:
        db = get_db()
        db.scans.insert_one(doc)
        return True
    except Exception as e:
        log_error("mongo", f"Failed to insert scan doc for {doc.get('scan_id')}: {e}", scan_id=doc.get("scan_id"))
        return False


def enqueue_scan(scan_mode: str, scan_type: str, *, template_ids=None, meta=None, priority: int = 5) -> dict:
    """
    Create a scan document and enqueue the Celery task if capacity allows.
    Returns dict with {scan_id, task_id (maybe None), status}
    """
    scan_id = str(uuid.uuid4())
    capacity = check_capacity()

    doc = {
        "scan_id": scan_id,
        "status": "pending" if capacity["status"] == "ok" else "queued",
        "scan_mode": scan_mode,
        "scan_type": scan_type,
        "template_ids": template_ids or [],
        "meta": meta or {},
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
        "results": [],
        "logs": [],
        "task_id": None,
        "priority": max(0, min(priority, 9)),
    }

    _safe_insert_scan_doc(doc)
    log_event("system", f"Created scan {scan_id} with status {doc['status']}", scan_id=scan_id)

    task_id = None
    if capacity["status"] == "ok":
        task = _process_scan.apply_async(
            args=[scan_id, scan_mode, scan_type, template_ids, meta],
            priority=doc["priority"],
        )
        task_id = task.id
        db = get_db()
        db.scans.update_one(
            {"scan_id": scan_id},
            {"$set": {"task_id": task_id, "status": "running", "updated_at": datetime.utcnow()}}
        )
        log_event("queue", f"Enqueued scan {scan_id} (task {task_id})", scan_id=scan_id)
    else:
        log_event("capacity", f"Capacity overloaded (cpu={capacity['cpu']} mem={capacity['memory']}); scan queued", scan_id=scan_id)

    return {"scan_id": scan_id, "task_id": task_id, "status": doc["status"] if task_id is None else "running"}


def requeue_waiting_scans(limit: int = 10) -> int:
    
    db = get_db()
    capacity = check_capacity()
    if capacity["status"] != "ok":
        return 0

    count = 0
    cursor = db.scans.find({"status": "queued"}).sort([("created_at", 1)]).limit(limit)
    for doc in cursor:
        task = _process_scan.apply_async(
            args=[doc["scan_id"], doc["scan_mode"], doc["scan_type"], doc.get("template_ids"), doc.get("meta")],
            priority=doc.get("priority", 5)
        )
        db.scans.update_one(
            {"_id": doc["_id"]},
            {"$set": {"task_id": task.id, "status": "running", "updated_at": datetime.utcnow()}}
        )
        log_event("queue", f"Re-enqueued queued scan {doc['scan_id']} (task {task.id})", scan_id=doc["scan_id"])
        count += 1
    return count


def cancel_scan(scan_id: str) -> bool:
    
    db = get_db()
    doc = db.scans.find_one_and_update(
        {"scan_id": scan_id, "status": {"$in": ["pending", "queued", "running"]}},
        {"$set": {"status": "cancelling", "updated_at": datetime.utcnow()}},
        return_document=ReturnDocument.AFTER,
    )
    if not doc:
        return False
    log_event("queue", f"Marked scan {scan_id} as cancelling", scan_id=scan_id)
    return True



@celery_app.task(bind=True, name="voltsec.process_scan", autoretry_for=(Exception,), retry_backoff=True, retry_jitter=True, max_retries=3)
@capture_errors(task_name="process_scan")
def _process_scan(self, scan_id: str, scan_mode: str, scan_type: str, template_ids=None, meta=None):
    
    db = get_db()

    try:
        doc = db.scans.find_one({"scan_id": scan_id})
        if not doc:
            log_error("system", f"Scan doc missing for {scan_id}")
            return {"status": "failed", "error": "missing-scan-doc"}

        if doc.get("status") == "cancelling":
            db.scans.update_one(
                {"scan_id": scan_id},
                {"$set": {"status": "cancelled", "updated_at": datetime.utcnow()}}
            )
            log_event("queue", f"Scan {scan_id} cancelled before start", scan_id=scan_id)
            return {"status": "cancelled"}

        db.scans.update_one(
            {"scan_id": scan_id},
            {"$set": {"status": "running", "started_at": datetime.utcnow(), "updated_at": datetime.utcnow()}}
        )
        log_event("scanner", f"Running scan {scan_id} ({scan_mode}/{scan_type})", scan_id=scan_id)

        
        if meta and "yaml_config" in meta:
            report = analyze_yaml_config(meta["yaml_config"])
            db.scans.update_one(
                {"scan_id": scan_id},
                {"$set": {
                    "status": "completed",
                    "completed_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow(),
                    "report": report,
                }}
            )
            log_event("scanner", f"YAML config scan completed for {scan_id}", scan_id=scan_id)
            return {"status": "completed", "scan_id": scan_id, "findings": len(report['issues'])}

        
        results = run_scan(scan_id, scan_mode, scan_type, template_ids=template_ids)

        raw_findings: list[dict] = []
        if isinstance(results, dict):
            raw_findings = results.get("report") or []
        elif isinstance(results, list):
            raw_findings = results

        filtered, suppressed = apply_false_positive_filters(raw_findings)

        db.scans.update_one(
            {"scan_id": scan_id},
            {"$set": {
                "status": "completed",
                "completed_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
                "results_raw": results,
                "results": filtered,
                "suppressed": suppressed,
            }}
        )
        log_event("scanner", f"Completed scan {scan_id} | findings={len(filtered)} suppressed={len(suppressed)}", scan_id=scan_id)

        try:
            generate_report(scan_id, format="html", include_suppressed=False)
        except Exception as report_err:
            log_error("report", f"Report generation failed for {scan_id}: {report_err}", scan_id=scan_id)

        return {"status": "completed", "scan_id": scan_id, "findings": len(filtered)}

    except Exception as unexpected:
        log_error("system", f"Unexpected error during scan processing: {unexpected}", scan_id=scan_id, exc=unexpected)
        db.scans.update_one(
            {"scan_id": scan_id},
            {"$set": {"status": "failed", "updated_at": datetime.utcnow(), "error": str(unexpected)}}
        )
        return {"status": "failed", "error": str(unexpected)}
