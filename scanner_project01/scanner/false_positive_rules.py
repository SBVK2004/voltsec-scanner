from typing import Callable, Dict, Any, List, Tuple
import ipaddress


Rule = Tuple[str, Callable[[Dict[str, Any]], bool]]



def _contains_common_benign_keywords(finding: Dict[str, Any]) -> bool:
   
    text = str(finding.get("description", "")).lower()
    benign_keywords = ["test", "dummy", "example", "localhost", "127.0.0.1"]
    return any(kw in text for kw in benign_keywords)


def _private_ip(finding: Dict[str, Any]) -> bool:
    
    target = finding.get("target") or finding.get("host")
    if not target:
        return False
    try:
        ip_obj = ipaddress.ip_address(target)
        return ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local
    except ValueError:
        return False


def _low_signal_200_ok(finding: Dict[str, Any]) -> bool:
    
    if finding.get("status_code") == 200:
        body = finding.get("body", "")
        if isinstance(body, str) and len(body) < 50:
            return True
    return False


def _informational_noise(finding: Dict[str, Any]) -> bool:
    
    severity = finding.get("severity", "").lower()
    return severity in ("info", "informational", "low")




rules: List[Rule] = [
    ("benign_keywords", _contains_common_benign_keywords),
    ("private_ip", _private_ip),
    ("low_signal_200_ok", _low_signal_200_ok),
    ("informational_noise", _informational_noise),
]


def apply_false_positive_filters(findings: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    
    if not isinstance(findings, list):
        return [], []

    filtered: List[Dict[str, Any]] = []
    suppressed: List[Dict[str, Any]] = []

    for f in findings:
        suppressed_by = []
        for rule_name, rule_func in rules:
            try:
                if rule_func(f):
                    suppressed_by.append(rule_name)
            except Exception:
                
                continue

        if suppressed_by:
            f["suppressed_by"] = suppressed_by
            suppressed.append(f)
        else:
            filtered.append(f)

    return filtered, suppressed
