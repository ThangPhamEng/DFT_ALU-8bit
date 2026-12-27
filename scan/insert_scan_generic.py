import re

NUM_CHAINS = 4
IN_FILE = "syn/alu8_netlist.v"
OUT_FILE = "scan/alu8_scan.v"

with open(IN_FILE, "r") as f:
    text = f.read()

# Chuẩn hóa tên gate tổ hợp sang module trong scan/stdcells.v
for g in ["AND", "OR", "XOR", "NOT"]:
    text = text.replace(f"\\$_{g}_", f"_{g}_").replace(f"$_{g}_", f"_{g}_")

# Bắt mọi loại \$_DFF_PN0_, \$_DFF_PN1_ (có hoặc không có \, comment /* ... */, nhiều dòng)
dff_pattern = re.compile(
    r'\\?(\$_S?DFF_[A-Z0-9]+_)\s+(\S+)(?:\s*/\*[^*]*\*/)?\s*\(([^;]+)\);',
    re.DOTALL
)
matches = list(dff_pattern.finditer(text))
print(f"Found {len(matches)} Flip-Flops -> splitting into {NUM_CHAINS} scan chains")

if not matches:
    raise RuntimeError("Không tìm thấy Flip-Flop nào trong syn/alu8_netlist.v!")

def parse_ports(port_str):
    return dict(re.findall(r'\.(\w+)\(([^)]+)\)', port_str))

# Thêm port scan vào module alu8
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

dffs_info = []
for m in matches:
    cell_type, inst_name, port_str = m.group(1), m.group(2), m.group(3)
    ports = parse_ports(port_str)
    dffs_info.append((m.group(0), cell_type, inst_name, ports))

# Chia đều Flip-Flop vào 4 scan chain
chains = [dffs_info[i::NUM_CHAINS] for i in range(NUM_CHAINS)]
scan_out_assigns = []

for c_idx, chain in enumerate(chains):
    prev_q = f"scan_in[{c_idx}]"
    for old_stmt, cell_type, inst_name, ports in chain:
        rst = ports.get("R", "rst_n")
        # DFF_PN1 (zero_reg) reset về 1 -> dùng SFF1, còn lại dùng SFF
        sff_mod = "SFF1" if "PN1" in cell_type else "SFF"
        new_stmt = (
            f"{sff_mod} {inst_name} (.C({ports['C']}), .R({rst}), "
            f".D({ports['D']}), .SI({prev_q}), .SE(scan_en), .Q({ports['Q']}));"
        )
        text = text.replace(old_stmt, new_stmt, 1)
        prev_q = ports["Q"]
    scan_out_assigns.append(f"  assign scan_out[{c_idx}] = {prev_q};")

# Chèn assign scan_out trước endmodule
text = text.replace("endmodule", "\n" + "\n".join(scan_out_assigns) + "\nendmodule")

with open(OUT_FILE, "w") as f:
    f.write(text)
print(f"Saved {OUT_FILE}")