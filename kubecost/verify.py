"""Verify real Kubecost API allocation for two synthetic local namespaces."""
import json
import sys
import time
from urllib.request import urlopen

low, high = sys.argv[1:]
base = "http://kubecost-cost-analyzer.kubecost.svc.cluster.local:9090"
query = "?window=10m&aggregate=namespace&accumulate=true"


def allocations(path):
    with urlopen(base + path + query, timeout=30) as response:
        result = json.load(response)
    if result.get("code") != 200 or not isinstance(result.get("data"), list):
        return {}
    rows = {}
    for allocation_set in result["data"]:
        for key in (low, high):
            entry = allocation_set.get(key)
            if entry:
                row = rows.setdefault(key, {"cpuCost": 0.0, "ramCost": 0.0, "totalCost": 0.0})
                for field in row:
                    row[field] += float(entry.get(field, 0) or 0)
    return rows


for _ in range(60):
    try:
        rows = allocations("/model/allocation/compute")
        if low in rows and high in rows:
            a, b = rows[low], rows[high]
            if 0 < a["cpuCost"] < b["cpuCost"] and 0 < a["ramCost"] < b["ramCost"] and 0 < a["totalCost"] < b["totalCost"]:
                print(json.dumps({"low": a, "high": b, "mode": "synthetic local prices"}, sort_keys=True))
                print("PASS: actual Kubecost API returned both namespaces; higher requests cost more")
                break
    except (OSError, ValueError, TypeError):
        pass
    time.sleep(5)
else:
    raise RuntimeError(f"allocation samples not ready: {rows if 'rows' in locals() else 'no response'}")
