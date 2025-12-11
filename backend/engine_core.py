# engine_core.py
import time
import multiprocessing

def init_shared_state():
    manager = multiprocessing.Manager()
    s = manager.dict()

    # per-strategy accounting
    s['positions'] = manager.dict()   # {'S1': {'qty': 0, 'avg_price': 0.0}, ...}
    s['realized_pnl'] = manager.dict()# {'S1': 0.0, ...}
    s['unrealized_pnl'] = manager.dict()
    s['latencies'] = manager.list()   # list of latencies (ms)
    s['last_price'] = 0.0
    s['status'] = "IDLE"
    lock = multiprocessing.Lock()
    return s, lock

def _ensure_strategy_state(shared_state, sid):
    if sid not in shared_state['positions']:
        shared_state['positions'][sid] = {'qty': 0, 'avg_price': 0.0}
    if sid not in shared_state['realized_pnl']:
        shared_state['realized_pnl'][sid] = 0.0
    if sid not in shared_state['unrealized_pnl']:
        shared_state['unrealized_pnl'][sid] = 0.0

def order_matching_engine(order, shared_state, lock):
    """
    Simple market fill OME:
    - order: {'id': 'S1', 'side': 'BUY'/'SELL', 'qty': int, 'price': float (optional)}
    - Execution at market (current tick price in shared_state['last_price'])
    - Updates positions, realized pnl on closes, records latency
    """
    start = time.time()
    with lock:
        sid = order['id']
        side = order['side']
        qty = int(order['qty'])
        price = order.get('price', shared_state.get('last_price', 0.0))

        _ensure_strategy_state(shared_state, sid)
        pos = dict(shared_state['positions'][sid])  # copy manager proxy to mutate safely

        # buy = positive qty, sell = negative qty
        signed_qty = qty if side == 'BUY' else -qty

        # If reducing or reversing position => compute realized PnL
        prev_qty = pos['qty']
        prev_avg = pos['avg_price']

        realized = 0.0
        if prev_qty != 0 and (prev_qty * signed_qty) < 0:
            # partial close or full close
            closing_qty = min(abs(signed_qty), abs(prev_qty))
            # realized PnL = (trade_price - avg_price) * closing_qty * sign(prev_qty)
            pnl_per_unit = (price - prev_avg) * (1 if prev_qty > 0 else -1)
            realized = pnl_per_unit * closing_qty
            shared_state['realized_pnl'][sid] = shared_state['realized_pnl'].get(sid, 0.0) + realized

            # adjust prev_qty
            new_prev_qty = prev_qty + signed_qty  # signed arithmetic
            if abs(new_prev_qty) < 1e-9:
                # flat
                pos['qty'] = 0
                pos['avg_price'] = 0.0
            else:
                pos['qty'] = new_prev_qty
                # if reversed, set avg_price to price
                if (prev_qty > 0 and new_prev_qty < 0) or (prev_qty < 0 and new_prev_qty > 0):
                    pos['avg_price'] = price
        else:
            # increasing same side or opening new
            total_value = prev_avg * prev_qty + price * signed_qty
            new_qty = prev_qty + signed_qty
            if new_qty == 0:
                pos['qty'] = 0
                pos['avg_price'] = 0.0
            else:
                pos['qty'] = new_qty
                pos['avg_price'] = total_value / new_qty

        # write back position
        shared_state['positions'][sid] = pos

        # update last_price
        shared_state['last_price'] = price

        # update unrealized pnl for all strategies (simple mark-to-market)
        for k in list(shared_state['positions'].keys()):
            p = dict(shared_state['positions'][k])
            if p['qty'] == 0:
                shared_state['unrealized_pnl'][k] = 0.0
            else:
                # unrealized = (market_price - avg_price) * qty (signed)
                shared_state['unrealized_pnl'][k] = (shared_state['last_price'] - p['avg_price']) * p['qty']

        latency_ms = (time.time() - start) * 1000
        shared_state['latencies'].append(latency_ms)

        # return an execution summary
        return {
            'strategy': sid,
            'executed_price': price,
            'qty': qty,
            'side': side,
            'realized': realized,
            'timestamp': time.time(),
            'latency_ms': latency_ms
        }
