import logging
from typing import Any, Dict, Optional, Union

from .template_loader import load_template
from .engine import get_scanner



logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

if not logger.handlers:  
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)



def process_yaml_template(template: Dict[str, Any], scan_request: Dict[str, Any]) -> Dict[str, Any]:
    """
    Executes YAML-defined scan steps using RuleScanner (engine).
    """
    scan_id = scan_request.get("scan_id", "unknown")
    target = scan_request.get("target", "http://localhost")

    logger.info(f"Processing YAML template for scan {scan_id} on target {target}")

    scanner = get_scanner(scan_id, template)
    if not scanner:
        logger.error(f"Scan {scan_id}: invalid template content")
        return {"status": "failed", "report": "Invalid template"}

    try:
        result = scanner.scan(target)
        if result:
            return {"status": "completed", "report": result}
        else:
            return {"status": "no_findings", "report": {}}
    except Exception as e:
        logger.error(f"Scan {scan_id} failed in YAML execution: {e}")
        return {"status": "failed", "report": str(e)}


def run_scan(scan_request: Dict[str, Any]) -> Dict[str, Any]:
    """
    Executes a security scan based on the provided request.
    """
    scan_id: str = str(scan_request.get("scan_id", "unknown"))
    scan_mode: Optional[str] = scan_request.get("scan_mode")
    scan_type: Optional[str] = scan_request.get("scan_type")

    if not scan_type:
        logger.error(f"Scan {scan_id} failed: scan_type missing")
        return {"scan_id": scan_id, "status": "failed", "report": "scan_type missing"}

    logger.info(f"Starting scan {scan_id} | mode={scan_mode} | type={scan_type}")

    
    template: Union[Dict[str, Any], Any, None] = None
    template_type: Optional[str] = None

    for t_type in ["yml", "py"]:
        template = load_template(scan_type, t_type)
        if template:
            template_type = t_type
            break

    if not template:
        logger.error(f"Scan {scan_id}: failed to load template")
        return {"scan_id": scan_id, "status": "failed", "report": "Template not found"}

    try:
        if isinstance(template, dict):  
            result = process_yaml_template(template, scan_request)
        else: 
            logger.info(f"Running Python scan for {scan_id}")
            if hasattr(template, "run_scan") and callable(template.run_scan):
                report_data = template.run_scan(scan_request)
                result = {"status": "completed", "report": report_data}
            else:
                raise AttributeError("Python template does not define run_scan()")

        result["scan_id"] = scan_id
        logger.info(f"Scan {scan_id} completed with status={result['status']}")

        

        return result

    except Exception as e:
        logger.error(f"Scan {scan_id} failed: {e}")
        return {"scan_id": scan_id, "status": "failed", "report": str(e)}



def run_scan_from_queue(scan_id: str, scan_mode: Optional[str], scan_type: str, template_ids=None, target: Optional[str] = None) -> Dict[str, Any]:
    """
    Wrapper to adapt the queue system call:
    run_scan(scan_id, scan_mode, scan_type, template_ids)
    into the original run_scan(scan_request) format.
    """
    scan_request = {
        "scan_id": scan_id,
        "scan_mode": scan_mode,
        "scan_type": scan_type,
        "template_ids": template_ids or [],
        "target": target or "http://localhost"
    }
    return run_scan(scan_request)
