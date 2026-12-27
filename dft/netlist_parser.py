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

    # 1. Bắt tất cả Flip-Flop generic: \$_DFF_PN0_, \$_DFF_PN1_, \$_SDFF_..._
    dff_pattern = re.compile(
        r'\\?(\$_S?DFF_[A-Z0-9]+_)\s+(\S+)(?:\s*/\*[^*]*\*/)?\s*\(([^;]+)\);',
        re.DOTALL
    )

    ppis = set()   # Ngõ ra Q của FF (Pseudo-Primary Inputs)
    ppos = set()   # Ngõ vào D của FF (Pseudo-Primary Outputs)
    dffs = []

    for m in dff_pattern.finditer(text):
        cell_type, inst_name, port_str = m.group(1), m.group(2), m.group(3)
        ports = dict(re.findall(r'\.(\w+)\(([^)]+)\)', port_str))
        q_net = ports.get("Q", "").strip()
        d_net = ports.get("D", "").strip()
        if q_net:
            ppis.add(q_net)
        if d_net:
            ppos.add(d_net)
        dffs.append((cell_type, inst_name, ports))

    # 2. Bắt tất cả cổng logic tổ hợp: \$_AND_, \$_OR_, \$_XOR_, \$_NOT_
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

    # 3. Thêm và BUNG BUS cho các Primary Inputs / Outputs của module alu8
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

    # 4. Sắp xếp gates theo thứ tự topological (từ PPI -> PPO)
    gates_sorted = topo_sort(gates, ppis)

    return {
        "gates": gates_sorted,
        "dffs": dffs,
        "ppis": sorted(ppis),
        "ppos": sorted(ppos),
        "nets": sorted(nets),
    }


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
    """Wrapper trả về tuple (gates_tuples, ppis, ppos) cho fault_sim.py & podem_atpg.py"""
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