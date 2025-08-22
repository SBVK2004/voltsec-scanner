# scanner/engine.py

import re
import logging
from typing import List, Dict, Tuple, Any, Optional
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from typing import Union, List, Optional


# -------------------------
# Logging Setup
# -------------------------
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


# -------------------------
# Scope Generator
# -------------------------


class ScopeGenerator:
    def __init__(self, scope: Optional[Union[str, List[str]]] = None):
        self.scope = scope

    def matches(self, target_scope: str) -> bool:
        if self.scope is None:
            return True
        if isinstance(self.scope, str):
            return self.scope.lower() == target_scope.lower()
        if isinstance(self.scope, list):
            return any(str(s).lower() == target_scope.lower() for s in self.scope)
        return True



scope_gen = ScopeGenerator()


# -------------------------
# BaseScanner (abstract)
# -------------------------
class BaseScanner:
    def __init__(self, scan_id: str, content: dict):
        self.scan_id = scan_id
        self.content = content
        self.session = self._init_session()

    def _init_session(self) -> requests.Session:
        """Initialize a session with retries."""
        session = requests.Session()
        retries = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[500, 502, 503, 504],
            allowed_methods=["GET", "POST", "PUT", "DELETE", "HEAD", "OPTIONS"]
        )
        adapter = HTTPAdapter(max_retries=retries)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session

    def scan(self, target: str) -> Dict[str, Any]:
        raise NotImplementedError


# -------------------------
# Shared Utilities
# -------------------------
def _part_content(resp, part: str) -> str:
    if part == "header":
        return "\n".join(f"{k}: {v}" for k, v in resp.headers.items())
    return resp.text


def _eval_matcher(matcher: Dict[str, Any], resp, url: str) -> Tuple[bool, List[str]]:
    mtype = matcher.get("type", "").lower()
    part = matcher.get("part", "body")
    content = _part_content(resp, part)
    poc_lines = []
    matched = False
    negative = matcher.get("negative", False)

    if mtype == "word":
        for word in matcher.get("words", []):
            found = word in content
            if (found and not negative) or (not found and negative):
                matched = True
                poc_lines.append(f"WORD matched: '{word}' in {part} @ {url}")

    elif mtype == "regex":
        for pattern in matcher.get("regex", []):
            found = re.search(pattern, content, re.I | re.S)
            if (found and not negative) or (not found and negative):
                matched = True
                poc_lines.append(f"REGEX matched: '{pattern}' in {part} @ {url}")

    elif mtype == "status":
        expected = matcher.get("status", [])
        found = resp.status_code in expected
        if (found and not negative) or (not found and negative):
            matched = True
            poc_lines.append(f"STATUS matched: received {resp.status_code} @ {url}")

    elif mtype == "header":
        header_name = matcher.get("name")
        found = header_name in resp.headers
        if (found and not negative) or (not found and negative):
            matched = True
            poc_lines.append(f"HEADER '{header_name}' presence={found} @ {url}")

    return matched, poc_lines


# -------------------------
# RuleScanner
# -------------------------
class RuleScanner(BaseScanner):
    """
    Unified scanner that can run nuclei-style or custom HTTP rules.
    """

    def scan(self, target: str) -> Dict[str, Any]:
        logger.info(f"[Scanner] Running {self.scan_id} on {target}")

        # Load requests list from template
        requests_list = (
            self.content.get("requests")
            or self.content.get("http")
            or self.content.get("dns")
            or self.content.get("headless")
        )

        if not requests_list:
            single_req = self.content.get("request")
            if single_req:
                requests_list = [single_req]
            else:
                logger.warning(f"[{self.scan_id}] No requests defined in template")
                return {
                    "scan_id": self.scan_id,
                    "target": target,
                    "status": "failed",
                    "findings": [],
                    "message": "No requests defined"
                }

        if isinstance(requests_list, dict):
            requests_list = [requests_list]

        info = self.content.get("info", {})
        name = info.get("name", self.scan_id)
        description = info.get("description", "No description.")

        poc_lines: List[str] = []

        for req in requests_list:
            method = req.get("method", "GET").upper()
            raw_paths = req.get("path", [])
            if isinstance(raw_paths, str):
                raw_paths = [raw_paths]

            paths = [
                p.replace("{{BaseURL}}", target.rstrip("/")).replace("{{target}}", target)
                for p in raw_paths
            ]
            matchers = req.get("matchers", self.content.get("matchers", []))

            for url in paths:
                try:
                    res = self.session.request(method, url, timeout=5)
                    logger.info(f"[{self.scan_id}] {method} {url} -> {res.status_code}")
                except Exception as e:
                    logger.error(f"[{self.scan_id}] Request failed for {url}: {e}")
                    continue

                for matcher in matchers:
                    matched, poc = _eval_matcher(matcher, res, url)
                    if matched:
                        poc_lines.extend(poc)

        return {
            "scan_id": self.scan_id,
            "name": name,
            "description": description,
            "target": target,
            "status": "completed" if poc_lines else "no_match",
            "findings": poc_lines
        }


# -------------------------
# get_scanner function
# -------------------------
def get_scanner(file_name: str, content: dict) -> Optional[BaseScanner]:
    """
    Returns the appropriate scanner object for a template.
    """
    if not isinstance(content, dict):
        logger.error(f"Invalid template content for {file_name}")
        return None
    return RuleScanner(file_name, content)
