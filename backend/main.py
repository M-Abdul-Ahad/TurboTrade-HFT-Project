# main.py
import argparse
import multiprocessing
from engine_core import init_shared_state
from strategies import strategy_worker
from data_producer import run_producer_queue

def start(mode='test', csv='data/historical_data.csv', interval=0.2):
    print("Starting engine | mode =", mode)
    shared_state, lock = init_shared_state()
    data_queue = multiprocessing.Queue()

    # --- START 4 STRATEGY PROCESSES ---
    workers = []
    # example snippet inside main.start()
    for sid in ["S1","S2","S3","S4","S5","S6","S7","S8","S9","S10"]:
        p = multiprocessing.Process(target=strategy_worker, args=(sid, data_queue, shared_state, lock))
        p.start()
        workers.append(p)


    # --- START PRODUCER PROCESS ---
    prod = multiprocessing.Process(target=run_producer_queue, args=(data_queue, mode, csv, 'BTC-USD', interval))
    prod.start()
    workers.append(prod)

    # Wait for producer to finish
    prod.join()

    # Wait for all strategies to receive STOP and exit
    for p in workers:
        p.join()

    # Summary
    print("\n=== SIMULATION COMPLETE ===")
    print("Realized PnL:", dict(shared_state['realized_pnl']))
    print("Unrealized PnL:", dict(shared_state['unrealized_pnl']))
    print("Positions:", dict(shared_state['positions']))

    if len(shared_state['latencies']) > 0:
        print("Avg latency ms:", sum(shared_state['latencies'])/len(shared_state['latencies']))
    else:
        print("Avg latency ms: 0")

if __name__ == "__main__":
    multiprocessing.set_start_method("spawn")  # IMPORTANT FOR WINDOWS
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['test','realtime'], default='test')
    parser.add_argument('--csv', default='data/historical_data.csv')
    parser.add_argument('--interval', type=float, default=0.2)
    args = parser.parse_args()
    start(mode=args.mode, csv=args.csv, interval=args.interval)
