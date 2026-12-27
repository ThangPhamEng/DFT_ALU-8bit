import re

NUM_CHAINS = 4
IN_FILE = "syn/alu_sky130.v"
OUT_FILE = "scan/alu_scan_sky130.v"

with open(IN_FILE, "r") as f:
    text = f.read()

# 1. Tìm tất cả DFF có async reset (dfrtp) hoặc set (dfstp) trong netlist SKY130
dff_pattern = re.compile(
    r'(sky130_fd_sc_hd__df[rs]tp_\d+)\s+(\S+)\s*\(([^;]+)\);'
)
matches = list(dff_pattern.finditer(text))
print(f"Found {len(matches)} Flip-Flops -> splitting into {NUM_CHAINS} scan chains")

if not matches:
    raise RuntimeError("Không tìm thấy cell dfrtp/dfstp nào trong syn/alu_sky130.v!")

def parse_ports(port_str):
    return dict(re.findall(r'\.(\w+)\(([^)]+)\)', port_str))

# 2. Thêm port scan vào module alu8
text = re.sub(
    r'(module\s+alu8\s*\([^)]+)\);',
    r'\1, scan_en, scan_in, scan_out);',
    text,
    count=1
)
text = text.replace(
    "output zero;",
    "output zero;\n  input scan_en;\n  input [3:0] scan_in;\n  output [3:0] scan_out;"
)

# 3. Chia đều các FF vào 4 scan chain
dffs_info = []
for m in matches:
    cell_type, inst_name, port_str = m.group(1), m.group(2), m.group(3)
    ports = parse_ports(port_str)
    scan_cell = cell_type.replace("df", "sdf")  # dfrtp_1 -> sdfrtp_1
    dffs_info.append((m.group(0), scan_cell, inst_name, ports))

chains = [dffs_info[i::NUM_CHAINS] for i in range(NUM_CHAINS)]
scan_out_assigns = []

for c_idx, chain in enumerate(chains):
    prev_q = f"scan_in[{c_idx}]"
    for old_stmt, scan_cell, inst_name, ports in chain:
        rst_pin = "RESET_B" if "RESET_B" in ports else "SET_B"
        new_stmt = (
            f"{scan_cell} {inst_name} (\n"
            f"    .CLK({ports['CLK']}),\n"
            f"    .D({ports['D']}),\n"
            f"    .Q({ports['Q']}),\n"
            f"    .{rst_pin}({ports[rst_pin]}),\n"
            f"    .SCD({prev_q}),\n"
            f"    .SCE(scan_en)\n"
            f"  );"
        )
        text = text.replace(old_stmt, new_stmt, 1)
        prev_q = ports["Q"]
    scan_out_assigns.append(f"  assign scan_out[{c_idx}] = {prev_q};")

# 4. Nối chân Q cuối của mỗi chain ra scan_out
text = text.replace("endmodule", "\n" + "\n".join(scan_out_assigns) + "\nendmodule")

with open(OUT_FILE, "w") as f:
    f.write(text)
print(f"Saved {OUT_FILE}")