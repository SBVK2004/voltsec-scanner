import requests
import os
from typing import List, Dict, Any, Optional, Union
import math
import psutil

def get_scanner_metrics() -> List[Dict[str, Any]]:
    """
    Collects real-time metrics (CPU, Memory, active scans) from all scanner deployments.
    Each scanner must expose a /metrics endpoint.
    """
    scanner_deployments = os.getenv("SCANNER_URLS", "scanner-render.voltsec.io,scanner-vps.voltsec.io,scanner-heroku.voltsec.io").split(',')
    metrics_data = []

    for scanner_url in scanner_deployments:
        try:
            response = requests.get(f"http://{scanner_url}/metrics", timeout=5)
            if response.status_code == 200:
                scanner_metrics = response.json()
                metrics_data.append({
                    "name": scanner_url,
                    "cpu_usage": scanner_metrics.get("cpu"),
                    "memory_usage": scanner_metrics.get("memory"),
                    "active_scans": scanner_metrics.get("active_tasks")
                })
            else:
                metrics_data.append({
                    "name": scanner_url,
                    "cpu_usage": None,
                    "memory_usage": None,
                    "active_scans": None
                })
        except Exception as e:
            print(f"Error fetching metrics for {scanner_url}: {e}")
            metrics_data.append({
                "name": scanner_url,
                "cpu_usage": None,
                "memory_usage": None,
                "active_scans": None
            })
    return metrics_data


def calculate_load_score(scanner_metrics: Dict[str, Any]) -> Union[float, str]:
    """
    Calculates a single load score based on a scanner's metrics.
    A lower score means less load.
    Returns "unavailable" if metrics are missing.
    """
    
    if (
        scanner_metrics["active_scans"] is None
        or scanner_metrics["cpu_usage"] is None
        or scanner_metrics["memory_usage"] is None
    ):
        return "unavailable"

    active_scans_weight = 0.5
    cpu_weight = 0.3
    memory_weight = 0.2

    active_scans = scanner_metrics["active_scans"]
    cpu_usage = scanner_metrics["cpu_usage"]
    memory_usage = scanner_metrics["memory_usage"]

    load_score = (
        (active_scans * active_scans_weight)
        + (cpu_usage * cpu_weight)
        + (memory_usage * memory_weight)
    )

    return load_score


def get_capacity_data() -> List[Dict[str, Any]]:
   
    all_metrics = get_scanner_metrics()
    capacity_data = []
    for metrics in all_metrics:
        load_score = calculate_load_score(metrics)
        
        capacity_data.append({
            "name": metrics["name"],
            "load": load_score
        })
    return capacity_data
def check_capacity():
    
    return {"status": "ok", "cpu": 10, "memory": 20}