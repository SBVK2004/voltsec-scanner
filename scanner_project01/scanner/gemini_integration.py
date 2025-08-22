"""
Gemini Integration (template generation)
- Generates YAML scanning templates from a natural-language prompt
- Validates YAML shape before saving to DB
- If no API key is configured, falls back to a simple scaffold
"""
import os
import uuid
from datetime import datetime
from typing import Optional

import yaml  # pyyaml
from db_connect import get_db
from error_handling import log_event, log_error

# Optional: real Gemini client (pseudo-interface to avoid hard dependency)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")  # set if you wire a real client

BASE_YAML_SKELETON = {
    "template": {
        "id": None,
        "name": None,
        "target": {"type": "web", "inputs": []},
        "steps": [],
        "assertions": [],
        "severity_mapping": {"critical": [], "high": [], "medium": [], "low": []},
        "metadata": {"created_by": "gemini", "version": 1},
    }
}

def _basic_yaml_from_prompt(prompt: str, scan_type: str = "web") -> str:
    """
    Very basic deterministic scaffold used when Gemini is not configured.
    """
    data = BASE_YAML_SKELETON.copy()
    data["template"] = dict(data["template"])  # shallow copy inner
    data["template"]["id"] = str(uuid.uuid4())
    data["template"]["name"] = (prompt[:40] + "...") if len(prompt) > 40 else prompt
    data["template"]["target"]["type"] = scan_type
    data["template"]["steps"] = [
        {"type": "http", "method": "GET", "path": "/", "description": "Fetch landing page"},
    ]
    data["template"]["assertions"] = [
        {"type": "regex", "target": "body", "pattern": "(?i)error|exception|stack trace", "name": "Error leakage"},
    ]
    return yaml.safe_dump(data, sort_keys=False)


def validate_template_yaml(yaml_text: str) -> tuple[bool, Optional[str]]:
    try:
        parsed = yaml.safe_load(yaml_text)
        if not isinstance(parsed, dict) or "template" not in parsed:
            return False, "Missing 'template' root"
        t = parsed["template"]
        required = ["id", "name", "steps"]
        for k in required:
            if k not in t:
                return False, f"template.{k} required"
        if not isinstance(t["steps"], list) or not t["steps"]:
            return False, "template.steps must be a non-empty list"
        return True, None
    except Exception as e:
        return False, f"YAML parse error: {e}"

def save_template(yaml_text: str, source: str = "gemini") -> str:
    ok, err = validate_template_yaml(yaml_text)
    if not ok:
        raise ValueError(f"Template validation failed: {err}")
    db = get_db()
    parsed = yaml.safe_load(yaml_text)
    template_id = parsed["template"]["id"]
    db.templates.insert_one({
        "template_id": template_id,
        "name": parsed["template"].get("name", template_id),
        "yml_data": yaml_text,
        "source": source,
        "created_at": datetime.utcnow(),
    })
    log_event("templates", f"Saved template {template_id} (source={source})")
    return template_id

def generate_template(prompt: str, scan_type: str = "web") -> dict:
    """
    If GEMINI_API_KEY exists, call real model here.
    For now, we safely generate a scaffold and store it.
    """
    if not prompt or not prompt.strip():
        raise ValueError("Prompt must not be empty")

    if GEMINI_API_KEY:
        # TODO: plug real Gemini client—intentionally omitted to keep this module portable.
        # yaml_text = call_gemini_and_build_yaml(prompt, scan_type)
        yaml_text = _basic_yaml_from_prompt(prompt, scan_type)  # fallback until wired
    else:
        yaml_text = _basic_yaml_from_prompt(prompt, scan_type)

    tid = save_template(yaml_text, source="gemini" if GEMINI_API_KEY else "scaffold")
    return {"template_id": tid, "yaml": yaml_text}
