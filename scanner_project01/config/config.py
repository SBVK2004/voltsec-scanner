import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# RabbitMQ
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
RABBITMQ_QUEUE = os.getenv("RABBITMQ_QUEUE", "scan_requests")

# Services
CAPACITY_MANAGER_URL = os.getenv("CAPACITY_MANAGER_URL", "http://capacity-manager.voltsec.io/capacity")
SCANNER_BASE_URL = os.getenv("SCANNER_BASE_URL", "http://{scanner}.voltsec.io")

# Logging
LOG_DIR = os.getenv("LOG_DIR", "./logs")
LOG_FILE = os.path.join(LOG_DIR, "orchestrator.log")
