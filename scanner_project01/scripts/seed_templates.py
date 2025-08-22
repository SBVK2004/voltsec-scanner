from pymongo import MongoClient

client = MongoClient("mongodb+srv://<username>:<password>@<cluster-url>/?retryWrites=true&w=majority")
db = client["scannerdb"]
col = db["templates"]

template_data = {
    "name": "Example Web Vuln",
    "description": "Detects a test vulnerability",
    "logic": "basic",
    "severity": "high",
    "scope": "web",
    "poc": "curl -I http://{{target}}/vulnerable",
    "location": "/vulnerable",
    "author": "Manaswi",
    "version": "1.0"
}

col.insert_one({
    "path": "web/example_vuln.yaml",
    "template": template_data
})

print(" Template inserted!")
