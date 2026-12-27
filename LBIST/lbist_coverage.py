import sys
sys.path.insert(0, "dft")

from netlist_parser import parse_yosys_netlist
from fault_sim import build_fault_list, fault_simulate_pattern


class LFSR16:
    """LFSR 16-bit khớp 100% với lbist/lbist_top.v (x^16 + x^14 + x^13 + x^11 + 1)."""
    def __init__(self, seed=0xACE1):
        self.state = seed & 0xFFFF

    def step(self):
        s = self.state
        fb = ((s >> 15) ^ (s >> 13) ^ (s >> 12) ^ (s >> 10)) & 1
        self.state = ((s << 1) | fb) & 0xFFFF
        return self.state


def lfsr_to_pattern(lfsr, pis):
    return {pi: (lfsr.step() & 1) for pi in pis}


def main():
    gates, pis, pos = parse_yosys_netlist("syn/alu8_netlist.v")
    faults = build_fault_list(gates, pis)
    total_faults = len(faults)

    checkpoints = [10, 20, 50, 100, 200, 500, 1000]
    max_pats = max(checkpoints)

    lfsr = LFSR16(seed=0xACE1)
    undetected = set(faults)

    print("=== LBIST FAULT COVERAGE vs. PATTERN COUNT ===")
    print(f"Total gates:  {len(gates)}")
    print(f"Total faults: {total_faults}")
    print("-" * 50)
    print(f"{'Patterns':>10} | {'Detected':>10} | {'Remaining':>10} | {'Coverage':>10}")
    print("-" * 50)

    for p in range(1, max_pats + 1):
        pat = lfsr_to_pattern(lfsr, pis)
        if undetected:
            detected_now = fault_simulate_pattern(gates, pat, pos, undetected)
            undetected -= detected_now

        if p in checkpoints:
            det_cnt = total_faults - len(undetected)
            cov = (det_cnt / total_faults * 100.0) if total_faults else 0.0
            print(f"{p:>10} | {det_cnt:>10} | {len(undetected):>10} | {cov:>9.2f}%")

    print("-" * 50)


if __name__ == "__main__":
    main()