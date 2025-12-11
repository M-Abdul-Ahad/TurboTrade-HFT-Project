# main.py
import multiprocessing
from concurrent.futures import ProcessPoolExecutor

from engine_core import init_shared_state
from strategies import strategy_worker
from data_producer import run_producer

def start_simulation():
    print("🔥 Starting Parallel HFT Engine...\n")

    shared_state, lock = init_shared_state()
    data_queue = multiprocessing.Queue()

    with ProcessPoolExecutor(max_workers=5) as exe:
        exe.submit(strategy_worker, "S1", data_queue, shared_state, lock)
        exe.submit(strategy_worker, "S2", data_queue, shared_state, lock)
        exe.submit(strategy_worker, "S3", data_queue, shared_state, lock)
        exe.submit(strategy_worker, "S4", data_queue, shared_state, lock)

        exe.submit(run_producer, data_queue)

if __name__ == "__main__":
    start_simulation()
