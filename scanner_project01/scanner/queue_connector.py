import json
import time
import pika
from pika.exceptions import AMQPConnectionError 
import requests



def find_best_scanner():
    """
    Dummy function to pick a scanner.
    In real code: query capacity manager (/capacity endpoint).
    """
    try:
        response = requests.get("http://localhost:5000/capacity", timeout=5)
        if response.status_code == 200:
            scanners = response.json()
            if not scanners:
                return None
           
            best = min(scanners, key=lambda s: s["load"])
            return best["name"]
        return None
    except Exception as e:
        print(f"[Capacity Manager Error] {e}")
        return None


def distribute_scan_task(scanner, request):
   
    try:
        url = f"http://{scanner}/scan/start"
        response = requests.post(url, json=request, timeout=5)
        if response.status_code == 200:
            print(f"[Task Sent] Scan {request['id']} assigned to {scanner}")
        else:
            print(f"[Task Error] {response.status_code} -> {response.text}")
    except Exception as e:
        print(f"[Task Distribution Exception] {e}")


def on_message_received(channel, method, properties, body):
    """
    A callback function that is triggered when a new message is received.
    This is where you handle the scan request.
    """
    try:
        
        scan_request = json.loads(body.decode("utf-8"))
        print(f"[Queue] Received new scan request: {scan_request}")

       
        best_scanner = find_best_scanner()

        if best_scanner:
            print(f"[Queue] Assigning task to {best_scanner}")
            distribute_scan_task(best_scanner, scan_request)

           
            channel.basic_ack(delivery_tag=method.delivery_tag)
        else:
            print("[Queue] No available scanners. Requeuing message...")
            channel.basic_reject(delivery_tag=method.delivery_tag, requeue=True)

    except Exception as e:
        print(f"[Message Processing Error] {e}")
        
        channel.basic_reject(delivery_tag=method.delivery_tag, requeue=True)



def start_queue_listener(queue_name):
    
    while True:
        try:
            
            connection = pika.BlockingConnection(
                pika.ConnectionParameters("localhost")
            )
            channel = connection.channel()

            
            channel.queue_declare(queue=queue_name, durable=True)

            
            channel.basic_consume(
                queue=queue_name,
                on_message_callback=on_message_received
            )

            print(f"[Queue] Listening for messages on '{queue_name}'...")
            channel.start_consuming()

        except AMQPConnectionError as e:
            print(f"[Queue Connection Error] Lost connection: {e}")
            time.sleep(5) 
        except Exception as e:
            print(f"[Queue Error] Unexpected: {e}")
            time.sleep(5)  



def run_orchestrator():
    """
    Main orchestrator loop. Starts the queue listener.
    """
    print("[Orchestrator] Starting...")
    start_queue_listener(queue_name="scan_requests")



if __name__ == "__main__":
    run_orchestrator()
