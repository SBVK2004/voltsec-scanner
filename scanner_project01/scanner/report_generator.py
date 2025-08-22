import os
from datetime import datetime
from pathlib import Path

from db_connect import get_db
from scanner.error_handling import log_event, log_error
from dotenv import load_dotenv


load_dotenv()


REPORT_DIR = Path(os.getenv("REPORT_DIR", "scanner/reports"))
REPORT_DIR.mkdir(parents=True, exist_ok=True)


try:
    from xhtml2pdf import pisa
except ImportError:
    pisa = None


def _generate_html_content(scan: dict, findings: list, suppressed: list, include_suppressed: bool) -> str:
    """
    Build HTML content for the report based on scan data and findings.
    """
    def ts(x): return x.strftime("%Y-%m-%d %H:%M:%S UTC") if x else "-"

    rows = []
    for f in findings:
        rows.append(f"""
        <tr>
            <td>{f.get('id', '-')}</td>
            <td>{f.get('name', '-')}</td>
            <td>{f.get('severity', 'info')}</td>
            <td><pre style="white-space:pre-wrap">{f.get('description', '')}</pre></td>
            <td><pre style="white-space:pre-wrap">{f.get('evidence', '')}</pre></td>
            <td><pre style="white-space:pre-wrap">{f.get('remediation', '')}</pre></td>
        </tr>
        """)

    suppressed_section = ""
    if include_suppressed and suppressed:
        sup_rows = []
        for s in suppressed:
            sup_rows.append(
                f"<li><strong>{s.get('name', '-')}</strong> — reason: {s.get('_suppressed_reason', 'rule')}</li>"
            )
        suppressed_section = f"""
        <h3>Suppressed (False-Positive) Findings</h3>
        <ul>{''.join(sup_rows)}</ul>
        """

    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<title>VoltSec Report — {scan['scan_id']}</title>
<style>
 body {{ font-family: Arial, sans-serif; margin: 24px; }}
 h1, h2, h3 {{ margin: 0.2rem 0; }}
 table {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
 th, td {{ border: 1px solid #ddd; padding: 8px; vertical-align: top; }}
 th {{ background: #f5f5f5; }}
 .meta span {{ display: inline-block; margin-right: 16px; }}
</style>
</head>
<body>
  <h1>VoltSec Scanner Report</h1>
  <div class="meta">
    <span><strong>Scan ID:</strong> {scan['scan_id']}</span>
    <span><strong>Mode/Type:</strong> {scan.get('scan_mode','-')} / {scan.get('scan_type','-')}</span>
    <span><strong>Created:</strong> {ts(scan.get('created_at'))}</span>
    <span><strong>Started:</strong> {ts(scan.get('started_at'))}</span>
    <span><strong>Completed:</strong> {ts(scan.get('completed_at'))}</span>
  </div>

  <h2>Findings ({len(findings)})</h2>
  <table>
    <thead>
      <tr>
        <th>ID</th><th>Name</th><th>Severity</th><th>Description</th><th>Evidence</th><th>Remediation</th>
      </tr>
    </thead>
    <tbody>
      {''.join(rows) if rows else '<tr><td colspan="6">No findings</td></tr>'}
    </tbody>
  </table>

  {suppressed_section}
</body>
</html>
"""


def generate_report(scan_id: str, *, format: str = "html", include_suppressed: bool = False) -> dict:
    
    db = get_db()
    scan = db.scans.find_one({"scan_id": scan_id})
    if not scan:
        raise ValueError(f"Scan {scan_id} not found")

    findings = scan.get("results", []) or []
    suppressed = scan.get("suppressed", []) or []

   
    html_content = _generate_html_content(scan, findings, suppressed, include_suppressed)
    html_path = REPORT_DIR / f"{scan_id}.html"
    html_path.write_text(html_content, encoding="utf-8")

    db.scans.update_one(
        {"scan_id": scan_id},
        {"$set": {
            "report_html": str(html_path),
            "report_generated_at": datetime.utcnow()
        }}
    )
    log_event("report", f"HTML report generated at {html_path}", scan_id=scan_id)

    if format.lower() == "pdf":
        if pisa:
            pdf_path = REPORT_DIR / f"{scan_id}.pdf"
            with open(pdf_path, "wb") as f:
                pisa.CreatePDF(html_content, dest=f)  # type: ignore
            db.scans.update_one({"scan_id": scan_id}, {"$set": {"report_pdf": str(pdf_path)}})
            log_event("report", f"PDF report generated at {pdf_path}", scan_id=scan_id)
            return {"path": str(pdf_path), "format": "pdf"}
        else:
            log_error("report", "PDF generation requested but xhtml2pdf not installed", scan_id=scan_id)

    return {"path": str(html_path), "format": "html"}
