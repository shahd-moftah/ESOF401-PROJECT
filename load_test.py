"""
Small traffic generator for the Task API.

It sends a mix of valid and invalid requests, so the monitoring stack has
something to show: successful requests, 404s and 400s, and different latencies.

Usage (from the project folder):
    python load_test.py                 # 200 requests against http://localhost:5000
    python load_test.py 500             # 500 requests
    python load_test.py 500 http://localhost:5000

It only uses the Python standard library, so it needs no extra installation.
"""

import json
import random
import sys
import threading
import time
import urllib.error
import urllib.request

THREADS = 8

results = {}
task_ids = []
lock = threading.Lock()
base_url = "http://localhost:5000"


def record(status):
    with lock:
        results[status] = results.get(status, 0) + 1


def call(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        base_url + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            body = response.read()
            record(response.status)
            return response.status, body
    except urllib.error.HTTPError as error:      # 4xx / 5xx answers
        record(error.code)
        return error.code, b""
    except Exception as error:                   # connection refused, timeout
        record(0)
        print("request failed:", error)
        return 0, b""


def worker(iterations):
    for _ in range(iterations):
        dice = random.random()
        if dice < 0.40:
            status, body = call("POST", "/tasks", {"title": "task-%d" % random.randint(1, 999)})
            if status == 201:
                task_ids.append(json.loads(body)["id"])
        elif dice < 0.65:
            call("GET", "/tasks")
        elif dice < 0.75:
            call("GET", "/health")
        elif dice < 0.85 and task_ids:
            call("GET", "/tasks/" + random.choice(task_ids))
        elif dice < 0.92 and task_ids:
            call("DELETE", "/tasks/" + random.choice(task_ids))
        elif dice < 0.96:
            call("GET", "/tasks/unknown-id")     # 404 + WARNING log on purpose
        else:
            call("POST", "/tasks", [1, 2, 3])    # 400 + ERROR log on purpose


def main():
    global base_url
    total_requests = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    if len(sys.argv) > 2:
        base_url = sys.argv[2]

    print("sending %d requests to %s with %d threads ..." % (total_requests, base_url, THREADS))
    started = time.time()
    per_thread, remainder = divmod(max(1, total_requests), THREADS)
    threads = [
        threading.Thread(target=worker, args=(per_thread + (1 if index < remainder else 0),))
        for index in range(THREADS)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    elapsed = time.time() - started

    total = sum(results.values())
    print("")
    print("--- load test finished ---")
    print("target   :", base_url)
    print("requests :", total)
    print("elapsed  : %.1f s" % elapsed)
    print("rate     : %.1f req/s" % (total / elapsed if elapsed else 0))
    for status in sorted(results):
        print("  status %-4s : %d" % (status, results[status]))


if __name__ == "__main__":
    main()
