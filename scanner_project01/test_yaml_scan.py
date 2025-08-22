import yaml
from scanner.queue_manager import enqueue_scan

with open("sample_config.yml", "r") as f:
    yaml_data = yaml.safe_load(f)


res = enqueue_scan(
    scan_mode="config",
    scan_type="yaml",
    meta={"yaml_config": yaml_data}
)

print("Enqueued YAML scan:", res)
