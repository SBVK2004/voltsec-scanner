
from scanner.queue_manager import enqueue_scan

if __name__ == "__main__":
    res = enqueue_scan(
        "quick",          
        "web",           
        
        priority=5
    )
    print(res)
