import sys
sys.path.insert(0, "dft")

from netlist_parser import parse_yosys_netlist
from fault_sim import build_fault_list, simulate_circuit


def misr16_step(misr, data4):
    fb = ((misr >> 15) ^ (misr >> 13) ^ (misr >> 12) ^ (misr >> 10)) & 1
    return (((misr << 1) | fb) ^ (data4 & 0xF)) & 0xFFFF


def compute_signature(gates, pis, pos, num_patterns=64):
    lfsr = 0xACE1
    misr = 0x0000
    for _ in range(num_patterns):
        pat = {}
        for i, pi in enumerate(pis):
            pat[pi] = (lfsr >> (i % 16)) & 1
        env = simulate_circuit(gates, pat, fault=None)
        resp = 0
        for j, po in enumerate(pos[:4]):
            if env.get(po, 0) == 1:
                resp |= (1 << j)
        misr = misr16_step(misr, resp)
        fb = ((lfsr >> 15) ^ (lfsr >> 13) ^ (lfsr >> 12) ^ (lfsr >> 10)) & 1
        lfsr = ((lfsr << 1) | fb) & 0xFFFF
    return misr


def main():
    gates, pis, pos = parse_yosys_netlist("syn/alu8_netlist.v")
    faults = build_fault_list(gates, pis)

    golden_sig = compute_signature(gates, pis, pos, num_patterns=64)
    print(f"Golden MISR-16 Signature = 16'h{golden_sig:04x}")

    aliased = 0
    detected = 0
    for f in faults[:100]:  # Quét nhanh 100 lỗi đại diện
        lfsr = 0xACE1
        misr = 0x0000
        for _ in range(64):
            pat = {pi: (lfsr >> (i % 16)) & 1 for i, pi in enumerate(pis)}
            env = simulate_circuit(gates, pat, fault=f)
            resp = 0
            for j, po in enumerate(pos[:4]):
                if env.get(po, 0) == 1:
                    resp |= (1 << j)
            misr = misr16_step(misr, resp)
            fb = ((lfsr >> 15) ^ (lfsr >> 13) ^ (lfsr >> 12) ^ (lfsr >> 10)) & 1
            lfsr = ((lfsr << 1) | fb) & 0xFFFF
        if misr == golden_sig:
            aliased += 1
        else:
            detected += 1

    print(f"Tested faults: {detected + aliased} | Detected: {detected} | Aliased/Masked: {aliased}")
    print(f"Theoretical aliasing probability (16-bit MISR): {1/65536:.6f}")


if __name__ == "__main__":
    main()