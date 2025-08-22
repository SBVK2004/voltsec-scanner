from dotenv import load_dotenv
import os
from pymongo import MongoClient


load_dotenv()

uri = os.getenv("MONGO_URI")
if not uri:
    raise ValueError("MONGO_URI not found in .env file")

client = MongoClient(uri)

print("Available databases in MongoDB Atlas:")
print(client.list_database_names())
