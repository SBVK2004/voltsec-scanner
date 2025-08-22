import time
import threading
import json
import requests
import pika
import logging
import os
from config import RABBITMQ_HOST, RABBITMQ_QUEUE, CAPACITY_MANAGER_URL, SCANNER_BASE_URL, LOG_FILE


# -------------------------------
# Setup Logging
# -------------------------------
os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)


# -------------------------------
# Queue Handling
# -------------------------------
def connect_queue():
    """Create a persistent connection to RabbitMQ."""
    connection = pika.BlockingConnection(pika.ConnectionParameters(RABBITMQ_HOST))
    channel = connection.channel()
    channel.queue_declare(queue=RABBITMQ_QUEUE, durable=True)
    return connection, channel


def on_new_scan_request(ch, method, properties, body):
    """Callback when a new scan request arrives."""
    try:
        scan_request = json.loads(body.decode("utf-8"))
        logging.info(f"New scan request received: {scan_request}")

        best_scanner = find_best_scanner()
        if best_scanner:
            logging.info(f"Distributing task {scan_request['id']} to scanner {best_scanner}")
            distribute_scan_task(best_scanner, scan_request)
            start_scan_monitor(scan_request["id"], best_scanner)
            ch.basic_ack(delivery_tag=method.delivery_tag)
        else:
            logging.warning("No available scanners. Re-queueing task.")
            requeue_scan_task(scan_request)
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

    except Exception as e:
        logging.error(f"Error processing scan request: {e}", exc_info=True)
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)


# -------------------------------
# Capacity Manager
# -------------------------------
def find_best_scanner():
    try:
        response = requests.get(CAPACITY_MANAGER_URL, timeout=5)
        response.raise_for_status()
        scanners = response.json()
        if not scanners:
            return None
        best = min(scanners, key=lambda s: s["load"])
        return best["name"].lower()
    except Exception as e:
        logging.error(f"Capacity Manager error: {e}", exc_info=True)
        return None


# -------------------------------
# Task Distribution
# -------------------------------
def distribute_scan_task(scanner, request):
    try:
        url = f"{SCANNER_BASE_URL.format(scanner=scanner)}/scan/start"
        payload = {
            "scan_id": request["id"],
            "scan_mode": request["scan_mode"],
            "scan_type": request["scan_type"]
        }
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        logging.info(f"Task {request['id']} started on {scanner}")
    except Exception as e:
        logging.error(f"Distribution error: {e}", exc_info=True)


# -------------------------------
# Scan Monitoring
# -------------------------------
def start_scan_monitor(scan_id, scanner):
    def monitor():
        logging.info(f"Started monitoring scan {scan_id} on {scanner}")
        while True:
            try:
                status_url = f"{SCANNER_BASE_URL.format(scanner=scanner)}/status/{scan_id}"
                response = requests.get(status_url, timeout=5)
                response.raise_for_status()
                status = response.json().get("status")

                if status == "completed":
                    logging.info(f"Scan {scan_id} completed. Fetching results...")
                    report_url = f"{SCANNER_BASE_URL.format(scanner=scanner)}/report/{scan_id}"
                    report_resp = requests.get(report_url, timeout=10)
                    if report_resp.status_code == 200:
                        logging.info(f"Report for scan {scan_id}: {report_resp.json()}")
                    break
            except Exception as e:
                logging.error(f"Monitor error for {scan_id}: {e}", exc_info=True)

            time.sleep(10)

    t = threading.Thread(target=monitor, daemon=True)
    t.start()


# -------------------------------
# Requeue Failed Tasks
# -------------------------------
def requeue_scan_task(request, max_retries=3):
    retries = request.get("retry", 0)
    if retries >= max_retries:
        logging.error(f"Task {request['id']} exceeded max retries. Dropping.")
        return

    request["retry"] = retries + 1
    try:
        connection, channel = connect_queue()
        channel.basic_publish(
            exchange="",
            routing_key=RABBITMQ_QUEUE,
            body=json.dumps(request),
            properties=pika.BasicProperties(
                delivery_mode=2  # make message persistent
            )
        )
        connection.close()
        logging.info(f"Task {request['id']} requeued (retry={request['retry']})")
    except Exception as e:
        logging.error(f"Requeue error: {e}", exc_info=True)


# -------------------------------
# Orchestrator Runner
# -------------------------------
def run_orchestrator():
    logging.info("Orchestrator starting...")
    try:
        connection, channel = connect_queue()
        channel.basic_qos(prefetch_count=1)  # Fair dispatch
        channel.basic_consume(queue=RABBITMQ_QUEUE, on_message_callback=on_new_scan_request)
        logging.info("Waiting for scan requests...")
        channel.start_consuming()
    except Exception as e:
        logging.critical(f"Fatal error in orchestrator: {e}", exc_info=True)
        time.sleep(10)  # backoff before restart


if __name__ == "__main__":
    run_orchestrator()
