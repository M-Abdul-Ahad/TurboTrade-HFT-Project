import multiprocessing
import time

def init_shared_state():
    manager = multiprocessing.Manager()
    shared_state = manager.dict()
    shared_state["pnl"] = manager.dict()
    shared_state["latency"] = manager.list()
    shared_state["status"] = "IDLE"
    lock = multiprocessing.Lock()
    return shared_state, lock


def order_matching_engine(order, shared_state, lock):
    start = time.time()

    with lock:
        strategy = order["id"]
        amount = order["amount"]

        profit = amount * 0.05  # dummy profit
        pnl = shared_state["pnl"]
        pnl[strategy] = pnl.get(strategy, 0) + profit
        shared_state["pnl"] = pnl

        latency = (time.time() - start) * 1000
        shared_state["latency"].append(latency)

        print(f"[OME] Updated P&L → {shared_state['pnl']} | Latency = {latency:.2f} ms")
