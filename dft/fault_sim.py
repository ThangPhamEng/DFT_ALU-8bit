# Mã hóa giá trị logic: 0, 1, None (X)
def eval_gate(gtype, in_vals):
    if gtype == "NOT":
        v = in_vals[0]
        return None if v is None else (1 - v)
    elif gtype == "AND":
        if 0 in in_vals:
            return 0
        if None in in_vals:
            return None
        return 1
    elif gtype == "OR":
        if 1 in in_vals:
            return 1
        if None in in_vals:
            return None
        return 0
    elif gtype == "XOR":
        if None in in_vals:
            return None
        return in_vals[0] ^ in_vals[1]
    raise ValueError(f"Unsupported gate type: {gtype}")


def build_fault_list(gates, pis):
    """Sinh danh sách Stuck-at-0/1 cho mọi ngõ vào/ra của gate và mọi PI/PPI (bao gồm a[i], b[i], op[i])."""
    faults = set()

    for _, ins, out in gates:
        for net in ins:
            if not net.startswith("1'"):
                faults.add((net, 0))
                faults.add((net, 1))
        if not out.startswith("1'"):
            faults.add((out, 0))
            faults.add((out, 1))

    for net in pis:
        if not net.startswith("1'"):
            faults.add((net, 0))
            faults.add((net, 1))

    return sorted(faults)


def _get_val(env, net):
    if net == "1'b0":
        return 0
    if net == "1'b1":
        return 1
    return env.get(net, None)


def simulate_circuit(gates, pis_values, fault=None):
    env = dict(pis_values)
    f_net, f_val = fault if fault else (None, None)

    if f_net is not None and f_net in env:
        env[f_net] = f_val

    for gtype, ins, out in gates:
        in_vals = [_get_val(env, n) for n in ins]
        val = eval_gate(gtype, in_vals)
        if out == f_net:
            val = f_val
        env[out] = val

    return env


def fault_simulate_pattern(gates, pis_values, pos, undetected_faults):
    good_env = simulate_circuit(gates, pis_values, fault=None)
    detected = set()

    for fault in undetected_faults:
        bad_env = simulate_circuit(gates, pis_values, fault=fault)
        for po in pos:
            g = good_env.get(po, None)
            b = bad_env.get(po, None)
            if g is not None and b is not None and g != b:
                detected.add(fault)
                break

    return detected