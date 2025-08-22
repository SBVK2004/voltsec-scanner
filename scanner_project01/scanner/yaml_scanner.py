import re

def analyze_yaml_config(yaml_data: dict) -> dict:
    
    issues = []

    
    for key, value in yaml_data.items():
        if isinstance(value, str) and re.search(r"(password|secret|token)", key, re.IGNORECASE):
            issues.append(f"Hardcoded secret found in '{key}'.")

    
    if "user" in str(yaml_data).lower() and "admin" in str(yaml_data).lower():
        issues.append("Possible weak/ default admin credentials in config.")

    
    if yaml_data.get("environment") == "development":
        issues.append("Running in development mode. Should be 'production' for security.")

    
    cors = yaml_data.get("cors_allowed_origins", [])
    if "*" in cors or "http://localhost:3000" in cors:
        issues.append("CORS allows localhost or wildcard, which is insecure.")

    
    if "users" in yaml_data:
        for user in yaml_data["users"]:
            if user.get("role") == "admin" and not user.get("last_login"):
                issues.append(f"Admin user {user['name']} has no last login timestamp.")

    return {
        "summary": f"{len(issues)} issues found" if issues else "No vulnerabilities found",
        "issues": issues
    }
