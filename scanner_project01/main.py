
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, Dict, Any
import logging
from datetime import datetime


from db_connect import get_db
from scanner import scan_runner

app = FastAPI(title="VoltSec Scanner API", version="1.0")


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


db = get_db()
scans_collection = db["scans"]


class ScanRequest(BaseModel):
    scan_id: str
    scan_mode: str
    scan_type: str

class ScanStatusResponse(BaseModel):
    scan_id: str
    status: str
    created_at: datetime
    completed_at: Optional[datetime] = None

class ScanReportResponse(ScanStatusResponse):
    report: Optional[Dict[str, Any]] = None

class StartScanResponse(BaseModel):
    message: str
    scan_id: str



@app.post(
    "/scan/start",
    response_model=StartScanResponse,
    responses={200: {"description": "Scan started successfully"}}
)
async def start_scan(
    request: Optional[ScanRequest] = None,
    scan_id: Optional[str] = Query(None),
    scan_mode: Optional[str] = Query(None),
    scan_type: Optional[str] = Query(None),
):
    """
    Start a scan task and store initial info in MongoDB.
    Accepts either JSON body or query params.
    """
    try:
        
        if request:
            scan_data = request.dict()
        elif scan_id and scan_mode and scan_type:
            scan_data = {"scan_id": scan_id, "scan_mode": scan_mode, "scan_type": scan_type}
        else:
            raise HTTPException(status_code=400, detail="Missing scan_id, scan_mode, or scan_type")

        scan_id_val: str = scan_data["scan_id"]  

        
        if scans_collection.find_one({"scan_id": scan_id_val}):
            raise HTTPException(status_code=400, detail="Scan ID already exists")

        
        scans_collection.insert_one({
            "scan_id": scan_id_val,
            "scan_mode": scan_data["scan_mode"],
            "scan_type": scan_data["scan_type"],
            "status": "running",
            "created_at": datetime.utcnow(),
            "report": None
        })

        
        result = scan_runner.run_scan(scan_data)

        
        scans_collection.update_one(
            {"scan_id": scan_id_val},
            {"$set": {
                "status": result.get("status", "completed"),
                "report": result.get("report"),
                "completed_at": datetime.utcnow()
            }}
        )

        return StartScanResponse(message="Scan started successfully", scan_id=scan_id_val)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to start scan: {e}")
        raise HTTPException(status_code=500, detail=str(e))



@app.get(
    "/status/{scan_id}",
    response_model=ScanStatusResponse,
    responses={200: {"description": "Returns scan status"}}
)
async def get_status(scan_id: Optional[str] = None, q: Optional[str] = Query(None, alias="scan_id")):
    
    if scan_id is not None:
        scan_id_val: str = scan_id
    elif q is not None:
        scan_id_val: str = q
    else:
        raise HTTPException(status_code=400, detail="scan_id is required")

    scan = scans_collection.find_one(
        {"scan_id": scan_id_val},
        {"_id": 0, "scan_id": 1, "status": 1, "created_at": 1, "completed_at": 1}
    )
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    return scan


@app.get(
    "/report/{scan_id}",
    response_model=ScanReportResponse,
    responses={200: {"description": "Returns scan report"}}
)
async def get_report(scan_id: Optional[str] = None, q: Optional[str] = Query(None, alias="scan_id")):
    
    if scan_id is not None:
        scan_id_val: str = scan_id
    elif q is not None:
        scan_id_val: str = q
    else:
        raise HTTPException(status_code=400, detail="scan_id is required")

    scan = scans_collection.find_one(
        {"scan_id": scan_id_val},
        {"_id": 0, "scan_id": 1, "status": 1, "report": 1, "created_at": 1, "completed_at": 1}
    )
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    return scan
