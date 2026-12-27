import re


class Gate:
    def __init__(self, gtype, name, inputs, output):
        self.gtype = gtype      # AND, OR, XOR, NOT
        self.name = name
        self.inputs = inputs    # list of net names
        self.output = output    # single net name

    def __repr__(self):
        return f"{self.gtype} {self.name} (in={self.inputs}, out={self.output})"


def parse_netlist(filepath="syn/alu8_netlist.v"):
    with open(filepath, "r") as f:
        text = f.read()

    # 1. Bắt tất cả Flip-Flop generic
    dff_pattern = re.compile(
        r'\\?(\$_S?DFF_[A-Z0-9]+_)\s+(\S+)(?:\s*/\*[^*]*\*/)?\s*\(([^;]+)\);',
        re.DOTALL
    )

    ppis = set()
    ppos = set()
    dffs = []
    dff_d_map = {}  # Map tên net Q -> tên net D (để lấy đúng Golden Response)

    for m in dff_pattern.finditer(text):
        cell_type, inst_name, port_str = m.group(1), m.group(2), m.group(3)
        ports = dict(re.findall(r'\.(\w+)\(([^)]+)\)', port_str))
        q_net = ports.get("Q", "").strip()
        d_net = ports.get("D", "").strip()
        if q_net:
            ppis.add(q_net)
        if d_net:
            ppos.add(d_net)
        if q_net and d_net:
            dff_d_map[q_net] = d_net
        dffs.append((cell_type, inst_name, ports))

    # 2. Bắt cổng logic tổ hợp
    gate_pattern = re.compile(
        r'\\?\$_(AND|OR|XOR|NOT)_\s+(\S+)(?:\s*/\*[^*]*\*/)?\s*\(([^;]+)\);',
        re.DOTALL
    )

    gates = []
    nets = set(ppis) | set(ppos)

    for m in gate_pattern.finditer(text):
        gtype, inst_name, port_str = m.group(1), m.group(2), m.group(3)
        ports = dict(re.findall(r'\.(\w+)\(([^)]+)\)', port_str))
        out_net = ports.get("Y", "").strip()
        in_nets = [ports[k].strip() for k in ("A", "B") if k in ports]

        if out_net and in_nets:
            gates.append(Gate(gtype, inst_name, in_nets, out_net))
            nets.add(out_net)
            nets.update(in_nets)

    # 3. Thêm và BUNG BUS cho các Primary Inputs / Outputs
    port_pattern = re.compile(
        r'^\s*(input|output)\s+(?:wire\s+|reg\s+)?(?:\[(\d+):(\d+)\]\s*)?([^;]+);',
        re.MULTILINE
    )
    for direction, msb, lsb, names_str in port_pattern.findall(text):
        for raw_name in names_str.split(","):
            name = raw_name.strip()
            if not name or (direction == "input" and name in ("clk", "rst_n")):
                continue

            if msb != "" and lsb != "":
                hi, lo = int(msb), int(lsb)
                step = 1 if hi >= lo else -1
                expanded = [f"{name}[{i}]" for i in range(lo, hi + step, step)]
            else:
                expanded = [name]

            if direction == "input":
                ppis.update(expanded)
            else:
                ppos.update(expanded)
            nets.update(expanded)

    gates_sorted = topo_sort(gates, ppis)

    return {
        "gates": gates_sorted,
        "dffs": dffs,
        "dff_d_map": dff_d_map,
        "ppis": sorted(ppis),
        "ppos": sorted(ppos),
        "nets": sorted(nets),
    }


def extract_scan_chains(scan_verilog="scan/alu8_scan.v", num_chains=4):
    """
    Tự động đọc thứ tự nối chuỗi (SI -> Q -> SI -> ... -> scan_out)
    từ file netlist đã chèn scan để đảm bảo ATPG dịch đúng bit vào đúng FF.
    """
    with open(scan_verilog, "r") as f:
        text = f.read()

    # Bắt các Flip-Flop đã chèn scan (SDFF / DFF có chân SI hoặc dùng assign/mux)
    sdff_pattern = re.compile(
        r'\b(\w*S?D?FF\w*)\s+(\S+)\s*\(([^;]+)\);',
        re.DOTALL
    )
    si_to_q = {}
    q_list = []

    for m in sdff_pattern.finditer(text):
        ports = dict(re.findall(r'\.(\w+)\(([^)]+)\)', m.group(3)))
        si = ports.get("SI", ports.get("SCD", "")).strip()
        q = ports.get("Q", "").strip()
        if si and q:
            si_to_q[si] = q
            q_list.append(q)

    chains = []
    for c in range(num_chains):
        chain = []
        cur = f"scan_in[{c}]"
        visited = set()
        while cur in si_to_q and cur not in visited:
            visited.add(cur)
            nxt_q = si_to_q[cur]
            chain.append(nxt_q)
            cur = nxt_q
        chains.append(chain)

    return chains


def topo_sort(gates, primary_inputs):
    ready = set(primary_inputs)
    remaining = list(gates)
    ordered = []

    while remaining:
        progress = False
        next_remaining = []
        for g in remaining:
            if all(inp.startswith("1'") or inp in ready for inp in g.inputs):
                ordered.append(g)
                ready.add(g.output)
                progress = True
            else:
                next_remaining.append(g)
        if not progress:
            ordered.extend(next_remaining)
            break
        remaining = next_remaining

    return ordered


def parse_yosys_netlist(filepath="syn/alu8_netlist.v"):
    data = parse_netlist(filepath)
    gates_tuples = [(g.gtype, g.inputs, g.output) for g in data["gates"]]
    return gates_tuples, data["ppis"], data["ppos"]


if __name__ == "__main__":
    data = parse_netlist("syn/alu8_netlist.v")
    print(f"Total gates: {len(data['gates'])}")
    print(f"Total DFFs:  {len(data['dffs'])}")
    print(f"Total PPIs:  {len(data['ppis'])}")
    print(f"Total PPOs:  {len(data['ppos'])}")
    print(f"Total nets:  {len(data['nets'])}")
    print(f"Sample DFF Q->D map (first 6): {list(data['dff_d_map'].items())[:6]}")
    chains = extract_scan_chains("scan/alu8_scan.v", num_chains=4)
    for i, ch in enumerate(chains):
        print(f"Scan Chain {i} (len={len(ch)}): {ch}")