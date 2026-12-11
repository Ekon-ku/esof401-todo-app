"""Generate normal traffic and some errors so the dashboards have data.

Usage:  python scripts/generate_traffic.py            (runs for 120 seconds)
        python scripts/generate_traffic.py --seconds 300
Uses only the Python standard library.
"""
import argparse
import json
import random
import time
import urllib.error
import urllib.request

BASE = "http://localhost:8000"
TITLES = ["Study for ESOF401", "Write the report", "Take screenshots",
          "Push to GitHub", "Check Grafana", "Buy groceries", "Call family"]


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as err:
        return err.code, None
    except urllib.error.URLError as err:
        print("Cannot reach the API:", err.reason)
        return 0, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=120)
    args = parser.parse_args()

    ids, counts = [], {}
    end = time.time() + args.seconds
    print(f"Sending traffic to {BASE} for {args.seconds}s ... (Ctrl+C to stop)")
    while time.time() < end:
        roll = random.random()
        if roll < 0.30:
            status, body = call("POST", "/todos", {"title": random.choice(TITLES)})
            if status == 201:
                ids.append(body["id"])
        elif roll < 0.55:
            status, _ = call("GET", "/todos")
        elif roll < 0.70 and ids:
            status, _ = call("PUT", f"/todos/{random.choice(ids)}", {"done": True})
        elif roll < 0.78 and ids:
            status, _ = call("DELETE", f"/todos/{ids.pop()}")
        elif roll < 0.85:
            status, _ = call("GET", "/health")
        elif roll < 0.91:
            status, _ = call("GET", f"/todos/{random.randint(5000, 9999)}")   # 404 -> warning log
        elif roll < 0.96:
            status, _ = call("POST", "/todos", {})                          # 400 -> warning log
        else:
            status, _ = call("GET", "/simulate-error")                      # 500 -> error log
        counts[status] = counts.get(status, 0) + 1
        time.sleep(random.uniform(0.05, 0.3))

    print("Done. Responses by status code:", dict(sorted(counts.items())))


if __name__ == "__main__":
    main()
