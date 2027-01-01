import time
from hashlib import scrypt

def measure(label, work):
    """Records the wall time and CPU time for a given function."""
    # record the start time and CPU time
    start_time = time.perf_counter()
    start_cpu = time.process_time()

    # run the work function
    work()

    # record the end time and CPU time
    end_time = time.perf_counter()
    end_cpu = time.process_time()

    # record the results
    result = f"{label}: Wall Time: {end_time - start_time:.2f}s, CPU Time: {end_cpu - start_cpu:.2f}s"
    print(result)

# Call it with the label "waiting" and work that sleeps for 0.5 seconds
measure("waiting", lambda: time.sleep(0.5))

# call it with the label "computing" and work that computes a hash using scrypt
measure("computing", lambda: scrypt(b"pw", salt=b"salt", n=2**17, r=8, p=1, maxmem=2**28))