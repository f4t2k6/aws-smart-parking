"""
Send many requests to POST /upload-url at the same moment and count the status codes.
Only upload links are created, no photo is uploaded.

WARNING: do not run this on AWS Learner Lab. The Lab allows 10 concurrent Lambdas and may
deactivate the account above that.

Usage: python scripts/test_throttling.py [number of requests, default 60]
"""
import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from send_photo import api_endpoint

BODY = json.dumps({"direction": "in", "contentType": "image/jpeg"}).encode()


def send(url, barrier):
    request = Request(url, data=BODY, headers={"Content-Type": "application/json"},
                      method="POST")
    barrier.wait()  # every thread starts together
    try:
        with urlopen(request, timeout=30) as response:
            return response.status
    except HTTPError as error:  # urllib raises for 4xx and 5xx
        return error.code


if __name__ == "__main__":
    total = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    url = f"{api_endpoint()}/upload-url"
    barrier = Barrier(total)
    start = time.time()
    with ThreadPoolExecutor(total) as pool:
        codes = list(pool.map(lambda _: send(url, barrier), range(total)))

    print(f"{total} requests in {time.time() - start:.1f} s")
    for code, count in sorted(Counter(codes).items()):
        print(f"  HTTP {code}: {count}")
    time.sleep(3)
    print("One request after 3 s: HTTP", send(url, Barrier(1)))
