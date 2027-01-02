import httpx
import concurrent.futures
import time

def fetch (kind):
    """GETs http://localhost:5001/{kind}/1 with httpx and returns the JSON for the kinds nutrition, price, and wine."""
    kind_url = f"http://localhost:5001/{kind}/1"
    response = httpx.get(kind_url)
    return response.json()


# time a plain loop over the three kinds and print the results

start_time = time.perf_counter()
nutrition = fetch("nutrition")
price = fetch("price")
wine = fetch("wine")
end_time = time.perf_counter()
print(f"Plain loop: Wall Time: {end_time - start_time:.2f}s, Nutrition: {nutrition}, Price: {price}, Wine: {wine}")


# open a ThreadPoolExecutor and run fetch over the kinds using the pool's map, then time and print the results.
with concurrent.futures.ThreadPoolExecutor() as executor:
    # Submit the three fetches to the executor using the map method wrapped in list(...), then time and print the results. 
    start_time = time.perf_counter()
    results = list(executor.map(fetch, ["nutrition", "price", "wine"]))
    end_time = time.perf_counter()
    nutrition, price, wine = results
    print(f"ThreadPoolExecutor: Wall Time: {end_time - start_time:.2f}s, Nutrition: {nutrition}, Price: {price}, Wine: {wine}")