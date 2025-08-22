
from pymongo import MongoClient, database
from dotenv import load_dotenv
import os, certifi


load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise RuntimeError(" MONGO_URI is not set in .env")

_client = MongoClient(MONGO_URI, tls=True, tlsCAFile=certifi.where())

def get_db() -> database.Database:
   
    try:
        _client.admin.command("ping")  
        db = _client["voltsec_scanner_db"]
        print("Successfully connected to MongoDB!")
        return db
    except Exception as e:
        raise RuntimeError(f" Failed to connect to MongoDB: {e}")
