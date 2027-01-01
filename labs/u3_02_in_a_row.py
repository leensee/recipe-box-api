import time
import httpx

# define the base URL for the slow server
BASE = "http://localhost:5001"
# define kinds of requests to make
KINDS = ["nutrition", "price", "wine"]
# record the overall start time
start_time = time.perf_counter()
# open one client for all the calls
with httpx.Client(base_url=BASE) as client:
    # loop over KINDS and record the time, request, and print how long it took for each
    for kind in KINDS:
        # record the start time for this request
        kind_start = time.perf_counter()
        # make the request to the slow server
        response = client.get(f"/{kind}/1")
        # record the end time for this request
        kind_end = time.perf_counter()
        # print the kind, status code, and how long it took
        print(f"{kind}: {response.status_code} ({kind_end - kind_start:.2f}s)")
# record the overall end time
end_time = time.perf_counter()
# print the total time for all requests
print(f"Total time: {end_time - start_time:.2f}s")