import random
from netlist_parser import parse_netlist, extract_scan_chains
from fault_sim import build_fault_list, fault_simulate_pattern, simulate_circuit

SEED = 42
INV_5 = {'0': '1', '1': '0', 'X': 'X', 'D': 'B', 'B': 'D'}


def eval_gate_5(gtype, ins):
    if gtype == "NOT":
        return INV_5[ins[0]]
    a, b = ins[0], ins[1]
    if gtype == "AND":
        if '0' in (a, b):
            return '0'
        if '1' == a:
            return b
        if '1' == b:
            return a
        if a == b:
            return a
        if {a, b} == {'D', 'B'}:
            return '0'
        return 'X'
    elif gtype == "OR":
        if '1' in (a, b):
            return '1'
        if '0' == a:
            return b
        if '0' == b:
            return a
        if a == b:
            return a
        if {a, b} == {'D', 'B'}:
            return '1'
        return 'X'
    elif gtype == "XOR":
        if 'X' in (a, b):
            return 'X'
        if a == '0':
            return b
        if b == '0':
            return a
        if a == '1':
            return INV_5[b]
        if b == '1':
            return INV_5[a]
        return '0' if a == b else '1'
    raise ValueError(f"Unsupported gate type: {gtype}")


class PodemATPG:
    def __init__(self, gates, pis, pos, max_backtracks=50, seed=SEED):
        self.gates = gates
        self.pis = pis
        self.pos = pos
        self.max_backtracks = max_backtracks
        self.rng = random.Random(seed)
        self.drivers = {out: (gtype, ins) for gtype, ins, out in gates}

    def _get5(self, env, net):
        if net == "1'b0":
            return '0'
        if net == "1'b1":
            return '1'
        return env.get(net, 'X')

    def imply(self, pi_assign, fault):
        f_net, f_val = fault
        env = {pi: pi_assign.get(pi, 'X') for pi in self.pis}

        if f_net in env:
            if env[f_net] == '1' and f_val == 0:
                env[f_net] = 'D'
            elif env[f_net] == '0' and f_val == 1:
                env[f_net] = 'B'

        for gtype, ins, out in self.gates:
            vals = [self._get5(env, n) for n in ins]
            res = eval_gate_5(gtype, vals)
            if out == f_net:
                if res == '1' and f_val == 0:
                    res = 'D'
                elif res == '0' and f_val == 1:
                    res = 'B'
            env[out] = res
        return env

    def objective(self, env, fault):
        f_net, f_val = fault
        cur = self._get5(env, f_net)
        if cur == 'X':
            return f_net, ('1' if f_val == 0 else '0')
        if cur not in ('D', 'B'):
            return None, None

        for gtype, ins, out in self.gates:
            if self._get5(env, out) != 'X':
                continue
            in_vals = [self._get5(env, n) for n in ins]
            if any(v in ('D', 'B') for v in in_vals):
                non_ctrl = '1' if gtype == "AND" else '0'
                for n, v in zip(ins, in_vals):
                    if v == 'X':
                        return n, non_ctrl
        return None, None

    def backtrace(self, net, target_val, env):
        val = target_val
        cur = net
        visited = set()
        while cur not in self.pis and cur in self.drivers and cur not in visited:
            visited.add(cur)
            gtype, ins = self.drivers[cur]
            if gtype == "NOT":
                val = '1' if val == '0' else '0'
            next_net = None
            for n in ins:
                if self._get5(env, n) == 'X':
                    next_net = n
                    break
            if next_net is None:
                break
            cur = next_net
        return cur, val

    def _podem_rec(self, pi_assign, fault):
        env = self.imply(pi_assign, fault)
        if any(self._get5(env, po) in ('D', 'B') for po in self.pos):
            return pi_assign
        if self.backtracks >= self.max_backtracks:
            return None

        obj_net, obj_val = self.objective(env, fault)
        if obj_net is None:
            return None

        pi, pi_val = self.backtrace(obj_net, obj_val, env)
        if pi not in self.pis:
            return None

        pi_assign[pi] = pi_val
        res = self._podem_rec(pi_assign, fault)
        if res is not None:
            return res

        self.backtracks += 1
        pi_assign[pi] = '1' if pi_val == '0' else '0'
        res = self._podem_rec(pi_assign, fault)
        if res is not None:
            return res

        pi_assign[pi] = 'X'
        return None

    def generate_pattern(self, fault):
        self.backtracks = 0
        pi_assign = {pi: 'X' for pi in self.pis}
        res = self._podem_rec(pi_assign, fault)
        if res is None:
            return None
        return {
            pi: (self.rng.randint(0, 1) if v == 'X' else int(v))
            for pi, v in res.items()
        }


def bits_to_int(pat, prefix, width):
    val = 0
    for i in range(width):
        if pat.get(f"{prefix}[{i}]", 0) == 1:
            val |= (1 << i)
    return val


def export_patterns_for_tb(patterns, gates, dff_d_map, chains, out_file="dft/atpg_patterns.txt"):
    """
    Xuất đầy đủ:
      a_hex b_hex op_hex ch0_bin ch1_bin ch2_bin ch3_bin y_exp_hex zero_exp
    - ch0..ch3: bit cần nạp vào scan_in[3:0] (đảo ngược để FF đầu tiên nằm đúng cuối chuỗi sau 7 nhịp dịch).
    - y_exp, zero_exp: lấy TỪ NGÕ VÀO D của FF (alu_out[i] / PPO), KHÔNG lấy từ ngõ ra Q (PPI).
    """
    with open(out_file, "w") as f:
        f.write("# a(8b) b(8b) op(3b) ch0(7b) ch1(7b) ch2(7b) ch3(7b) y_exp(8b) zero_exp(1b)\n")
        for pat in patterns:
            env = simulate_circuit(gates, pat, fault=None)
            a_val = bits_to_int(pat, "a", 8)
            b_val = bits_to_int(pat, "b", 8)
            op_val = bits_to_int(pat, "op", 3)

            # Đóng gói đúng 4 chuỗi scan chain (nếu netlist chưa parse được SI->Q thì pad 0)
            ch_strs = []
            for ch in chains:
                # Đảo thứ tự để bit cuối cùng được đẩy vào trước khi Shift-In
                bits = "".join(str(int(pat.get(q_net, 0))) for q_net in ch)
                bits = bits.ljust(7, "0")[:7]
                ch_strs.append(bits)

            # Lấy Golden Response từ ngõ vào D của FF y[i] và zero
            y_exp = 0
            for i in range(8):
                q_name = f"y[{i}]"
                d_name = dff_d_map.get(q_name, f"alu_out[{i}]")
                bit = env.get(d_name, 0)
                if bit == 1:
                    y_exp |= (1 << i)

            zero_d = dff_d_map.get("zero", "zero_next")
            zero_exp = env.get(zero_d, 0)
            if zero_exp is None:
                zero_exp = 0

            f.write(
                f"{a_val:02x} {b_val:02x} {op_val:x} "
                f"{ch_strs[0]} {ch_strs[1]} {ch_strs[2]} {ch_strs[3]} "
                f"{y_exp:02x} {int(zero_exp)}\n"
            )
    print(f"Exported {len(patterns)} ATPG full-scan patterns -> {out_file}")


def main():
    data = parse_netlist("syn/alu8_netlist.v")
    gates = [(g.gtype, g.inputs, g.output) for g in data["gates"]]
    pis = data["ppis"]
    pos = data["ppos"]
    dff_d_map = data["dff_d_map"]
    chains = extract_scan_chains("scan/alu8_scan.v", num_chains=4)
    faults = build_fault_list(gates, pis)

    print(f"Total gates:  {len(gates)}")
    print(f"Total PPIs:   {len(pis)}")
    print(f"Total PPOs:   {len(pos)}")
    print(f"Total faults: {len(faults)}")
    print(f"Random seed:  {SEED}")
    print("-" * 40)

    atpg = PodemATPG(gates, pis, pos, seed=SEED)
    undetected = set(faults)
    patterns = []

    for fault in list(faults):
        if fault not in undetected:
            continue
        pat = atpg.generate_pattern(fault)
        if pat is None:
            continue
        patterns.append(pat)
        detected_now = fault_simulate_pattern(gates, pat, pos, undetected)
        undetected -= detected_now

    detected_count = len(faults) - len(undetected)
    coverage = (detected_count / len(faults) * 100.0) if faults else 0.0

    print(f"Generated Test Patterns: {len(patterns)}")
    print(f"Detected Faults:         {detected_count} / {len(faults)}")
    print(f"Undetected/Aborted:      {len(undetected)}")
    print(f"Fault Coverage:          {coverage:.2f}%")

    export_patterns_for_tb(patterns, gates, dff_d_map, chains, "dft/atpg_patterns.txt")


if __name__ == "__main__":
    main()