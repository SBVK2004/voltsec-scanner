from dotenv import load_dotenv
import os
from db_connect import get_db
from datetime import datetime


load_dotenv()

db = get_db()
scan_id = "f7a0f17b-b488-43b3-a40a-0d39c49ac84d"

db.scans.update_one(
    {"scan_id": scan_id},
    {"$set": {
        "report": {
            "summary": "No vulnerabilities found.",
            "issues": [],
            "generated_at": datetime.utcnow().isoformat()
        }
    }}
)

print("✅ Fake report inserted!")
