import sys
sys.path.insert(0, "dft")

from netlist_parser import parse_yosys_netlist, extract_scan_chains
from fault_sim import build_fault_list, fault_simulate_pattern


class LFSR16:
    """Khớp 100% đa thức và seed với LBIST_top.v (x^16 + x^14 + x^13 + x^11 + 1)."""
    def __init__(self, seed=0xACE1):
        self.state = seed & 0xFFFF

    def step(self):
        s = self.state
        fb = ((s >> 15) ^ (s >> 13) ^ (s >> 12) ^ (s >> 10)) & 1
        self.state = ((s << 1) | fb) & 0xFFFF
        return self.state


def hw_lbist_capture_pattern(lfsr, pis, chains, chain_len=7):
    """
    Mô phỏng đúng 7 chu kỳ dịch scan_in = lfsr[3:0] vào 4 scan chain
    và nối thẳng a = lfsr[7:0], b = lfsr[15:8], op = lfsr[10:8] như LBIST_top.v.
    """
    shift_regs = [[0] * chain_len for _ in range(len(chains))]
    for _ in range(chain_len):
        s = lfsr.state
        for c in range(len(chains)):
            shift_regs[c] = [((s >> c) & 1)] + shift_regs[c][:-1]
        lfsr.step()

    s = lfsr.state
    pat = {pi: 0 for pi in pis}

    # Gán PI từ LFSR đúng theo LBIST_top.v
    for i in range(8):
        if f"a[{i}]" in pat:
            pat[f"a[{i}]"] = (s >> i) & 1
        if f"b[{i}]" in pat:
            pat[f"b[{i}]"] = (s >> (8 + i)) & 1
    for i in range(3):
        if f"op[{i}]" in pat:
            pat[f"op[{i}]"] = (s >> (8 + i)) & 1

    # Gán PPI từ trạng thái thực tế trong 4 scan chain
    for c, ch in enumerate(chains):
        for idx, q_net in enumerate(ch):
            if q_net in pat and idx < chain_len:
                pat[q_net] = shift_regs[c][idx]

    return pat


def main():
    gates, pis, pos = parse_yosys_netlist("syn/alu8_netlist.v")
    chains = extract_scan_chains("scan/alu8_scan.v", num_chains=4)
    faults = build_fault_list(gates, pis)
    total_faults = len(faults)

    checkpoints = [10, 20, 50, 100, 200, 500, 1000]
    max_pats = max(checkpoints)

    lfsr = LFSR16(seed=0xACE1)
    undetected = set(faults)

    print("=== HARDWARE-ACCURATE LBIST FAULT COVERAGE vs. PATTERN COUNT ===")
    print(f"Total gates:  {len(gates)}")
    print(f"Total faults: {total_faults}")
    print("-" * 52)
    print(f"{'Patterns':>10} | {'Detected':>10} | {'Remaining':>10} | {'Coverage':>10}")
    print("-" * 52)

    for p in range(1, max_pats + 1):
        pat = hw_lbist_capture_pattern(lfsr, pis, chains, chain_len=7)
        if undetected:
            detected_now = fault_simulate_pattern(gates, pat, pos, undetected)
            undetected -= detected_now

        if p in checkpoints:
            det_cnt = total_faults - len(undetected)
            cov = (det_cnt / total_faults * 100.0) if total_faults else 0.0
            print(f"{p:>10} | {det_cnt:>10} | {len(undetected):>10} | {cov:>9.2f}%")

    print("-" * 52)


if __name__ == "__main__":
    main()