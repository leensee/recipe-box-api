import time

def measure(label, work):
    """record the wall time and CPU time of a function and print the results."""
    start_wall = time.perf_counter()
    start_cpu = time.process_time()
    work()
    end_wall = time.perf_counter()
    end_cpu = time.process_time()
    print(f"{label}: wall time: {end_wall - start_wall:.2f}s, cpu time: {end_cpu - start_cpu:.2f}s")

# call it to measure sum(range(50_000_000))
measure("sum(range(50_000_000))", lambda: sum(range(50_000_000)))