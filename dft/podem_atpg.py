import random
from netlist_parser import parse_yosys_netlist
from fault_sim import build_fault_list, simulate

def inv5(v):
    return {0: 1, 1: 0, 'X': 'X', 'D': 'DB', 'DB': 'D'}[v]

def and5(a, b):
    if a == 0 or b == 0: return 0
    if a == 1: return b
    if b == 1: return a
    if a == b: return a
    if {a, b} == {'D', 'DB'}: return 0
    return 'X'

def or5(a, b):
    if a == 1 or b == 1: return 1
    if a == 0: return b
    if b == 0: return a
    if a == b: return a
    if {a, b} == {'D', 'DB'}: return 1
    return 'X'

def xor5(a, b):
    if 'X' in (a, b): return 'X'
    if a == 0: return b
    if b == 0: return a
    if a == 1: return inv5(b)
    if b == 1: return inv5(a)
    if a == b: return 0
    return 1

def eval5(gtype, ins):
    if gtype == "NOT": return inv5(ins[0])
    if gtype == "AND": return and5(ins[0], ins[1])
    if gtype == "OR":  return or5(ins[0], ins[1])
    if gtype == "XOR": return xor5(ins[0], ins[1])
    raise ValueError(gtype)

class PodemATPG:
    def __init__(self, gates, pis, pos, max_backtracks=50):
        self.gates = gates
        self.pis = pis
        self.pos = pos
        self.driver = {out: (gt, ins) for gt, ins, out in gates}
        self.max_backtracks = max_backtracks
        self.backtracks = 0

    def imply(self, pi_assign, fault):
        fnet, fval = fault
        vals = dict(pi_assign)
        if fnet in vals and vals[fnet] != 'X':
            if fval == 0 and vals[fnet] == 1: vals[fnet] = 'D'
            elif fval == 1 and vals[fnet] == 0: vals[fnet] = 'DB'
        for gt, ins, out in self.gates:
            v = eval5(gt, [vals.get(i, 'X') for i in ins])
            if out == fnet and v != 'X':
                if fval == 0 and v == 1: v = 'D'
                elif fval == 1 and v == 0: v = 'DB'
            vals[out] = v
        return vals

    def d_frontier(self, vals):
        return [
            (gt, ins, out)
            for gt, ins, out in self.gates
            if vals.get(out, 'X') == 'X' and any(vals.get(i) in ('D', 'DB') for i in ins)
        ]

    def objective(self, vals, fault):
        fnet, fval = fault
        if vals.get(fnet, 'X') == 'X':
            return fnet, 1 - fval
        df = self.d_frontier(vals)
        if not df:
            return None, None
        gt, ins, _ = df[0]
        nc = 1 if gt == "AND" else 0
        for i in ins:
            if vals.get(i, 'X') == 'X':
                return i, nc
        return None, None

    def backtrace(self, net, val, vals):
        cur, cur_v = net, val
        visited = set()
        while cur not in self.pis and cur in self.driver and cur not in visited:
            visited.add(cur)
            gt, ins = self.driver[cur]
            if gt == "NOT":
                cur_v = 1 - cur_v
            nxt = next((i for i in ins if vals.get(i, 'X') == 'X'), ins[0])
            cur = nxt
        return cur, cur_v

    def solve(self, fault):
        self.backtracks = 0
        pi_assign = {p: 'X' for p in self.pis}
        if not self._podem(pi_assign, fault):
            return None
        return {p: (random.randint(0, 1) if v == 'X' else v) for p, v in pi_assign.items()}

    def _podem(self, pi_assign, fault):
        if self.backtracks > self.max_backtracks:
            return False
        vals = self.imply(pi_assign, fault)
        if any(vals.get(po) in ('D', 'DB') for po in self.pos):
            return True
        if vals.get(fault[0], 'X') != 'X' and not self.d_frontier(vals):
            return False
        obj_net, obj_val = self.objective(vals, fault)
        if obj_net is None:
            return False
        pi, val = self.backtrace(obj_net, obj_val, vals)
        if pi not in pi_assign or pi_assign[pi] != 'X':
            return False
        for try_v in (val, 1 - val):
            pi_assign[pi] = try_v
            if self._podem(pi_assign, fault):
                return True
            self.backtracks += 1
        pi_assign[pi] = 'X'
        return False

def main():
    gates, pis, pos = parse_yosys_netlist("syn/alu8_netlist.v")
    faults = build_fault_list(gates, pis)
    atpg = PodemATPG(gates, pis, pos)

    detected = set()
    patterns = []
    aborted = 0

    print(f"Total gates:  {len(gates)}")
    print(f"Total PPIs:   {len(pis)}")
    print(f"Total PPOs:   {len(pos)}")
    print(f"Total faults: {len(faults)}")
    print("-" * 40)

    for f in faults:
        if f in detected:
            continue
        pat = atpg.solve(f)
        if pat is None:
            aborted += 1
            continue
        patterns.append(pat)
        good = simulate(gates, pat)
        for cand in faults:
            if cand in detected:
                continue
            bad = simulate(gates, pat, fault=cand)
            if any(good.get(po, 0) != bad.get(po, 0) for po in pos):
                detected.add(cand)

    fc = (100.0 * len(detected) / len(faults)) if faults else 0.0
    print(f"Generated Test Patterns: {len(patterns)}")
    print(f"Detected Faults:         {len(detected)} / {len(faults)}")
    print(f"Undetected/Aborted:      {aborted}")
    print(f"Fault Coverage:          {fc:.2f}%")

if __name__ == "__main__":
    main()