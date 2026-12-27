def eval_gate(gtype, in_vals):
    if gtype == "AND": return 1 if all(v == 1 for v in in_vals) else 0
    if gtype == "OR":  return 1 if any(v == 1 for v in in_vals) else 0
    if gtype == "XOR": return in_vals[0] ^ in_vals[1]
    if gtype == "NOT": return 1 - in_vals[0]
    raise ValueError(f"Unknown gate: {gtype}")

def simulate(gates, pi_vals, fault=None):
    vals = dict(pi_vals)
    if fault and fault[0] in vals:
        vals[fault[0]] = fault[1]
    for gtype, ins, out in gates:
        in_v = [vals.get(i, 0) for i in ins]
        v = eval_gate(gtype, in_v)
        if fault and fault[0] == out:
            v = fault[1]
        vals[out] = v
    return vals

def build_fault_list(gates, pis):
    nets = set(pis)
    for _, ins, out in gates:
        nets.update(ins)
        nets.add(out)
    return [(n, val) for n in sorted(nets) for val in (0, 1)]