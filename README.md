# DFT cho ALU 8-bit: Scan Chain, ATPG (PODEM) và Logic BIST

Project thực hành Design-for-Test (DFT) trên một ALU 8-bit có thanh ghi ở ngõ vào và ngõ ra, đi từ RTL đến tổng hợp, chèn scan, sinh test pattern, LBIST, mô phỏng Gate-Level (GLS) và phân tích timing (STA) trên thư viện SkyWater SKY130.

## Mục lục

 1. [Tóm tắt kết quả](#1-tóm-tắt-kết-quả)
 2. [Thiết kế ALU](#2-thiết-kế-alu)
 3. [Schematic](#3-schematic)
 4. [Luồng thực hiện](#4-luồng-thực-hiện)
 5. [Cấu trúc thư mục](#5-cấu-trúc-thư-mục)
 6. [Cài đặt công cụ](#6-cài-đặt-công-cụ)
 7. [Hướng dẫn chạy và log dẫn chứng](#7-hướng-dẫn-chạy-và-log-dẫn-chứng)
 8. [Mô phỏng lỗi stuck-at](#8-mô-phỏng-lỗi-stuck-at)
 9. [Các cải tiến đã hoàn thành & Hạn chế hiện tại](#9-các-cải-tiến-đã-hoàn-thành--hạn-chế-hiện-tại)
10. [Hướng phát triển](#10-hướng-phát-triển)

## 1. Tóm tắt kết quả

| Hạng mục | Kết quả | Log |
| :--- | :--- | :--- |
| Mô phỏng RTL | 9/9 test PASS | [rtl_sim.log](log/rtl_sim.log) |
| Tổng hợp generic | 255 cell, gồm 28 flip-flop | [synth_generic.log](log/synth_generic.log) |
| Tổng hợp SKY130 (trước scan) | 160 cell, diện tích 1477.67 µm² | [synth_sky130.log](log/synth_sky130.log) |
| Scan insertion | 28 FF chia 4 chain, mỗi chain 7 FF | [scan_generic.log](log/scan_generic.log), [scan_insert.log](log/scan_insert.log) |
| Kiểm tra liên tục scan chain | 4/4 chain PASS | [scan_sim.log](log/scan_sim.log) |
| ATPG (PODEM, seed 42) | 548/548 fault, coverage 100.00%, 33 pattern | [podem_atpg.log](log/podem_atpg.log) |
| Mô phỏng ATPG Full-Scan (Generic) | **TOTAL=33 \| PASS=33 \| FAIL=0** | [atpg_scan_golden.log](log/atpg_scan_golden.log) |
| Mô phỏng ATPG Full-Scan (Multi-fault) | **TOTAL=33 \| PASS=25 \| FAIL=8** | [atpg_scan_multifault.log](log/atpg_scan_multifault.log) |
| Mô phỏng ATPG Full-Scan (SKY130 GLS) | **TOTAL=33 \| PASS=33 \| FAIL=0** | [sky130_gl_sim.log](log/sky130_gl_sim.log) |
| Kiểm tra Aliasing MISR 16-bit (Python) | Golden `16'h1344`; 100 lỗi: 39 Detected, 61 Aliased/Masked | [lbist_aliasing.log](log/lbist_aliasing.log) |
| LBIST Verilog (Golden vs. Faulty) | Golden `16'h28a9` vs. Faulty `16'h9177` | [lbist_verilog_golden.log](log/lbist_verilog_golden.log), [lbist_verilog_fault.log](log/lbist_verilog_fault.log) |
| STA functional (10 ns) | Setup slack 7.284 ns, hold slack 0.197 ns | [sta_func.log](log/sta_func.log) |
| STA scan shift (50 ns) | Setup slack 44.355 ns, hold slack 0.147 ns | [sta_scan.log](log/sta_scan.log) |

## 2. Thiết kế ALU

File: [rtl/alu.v](rtl/alu.v), module `alu8`.

| Port | Hướng | Độ rộng | Mô tả |
| :--- | :--- | :--- | :--- |
| `clk` | input | 1 | Clock, cạnh lên |
| `rst_n` | input | 1 | Reset bất đồng bộ, tích cực mức thấp |
| `a`, `b` | input | 8 | Toán hạng |
| `op` | input | 3 | Mã phép toán |
| `y` | output | 8 | Kết quả |
| `zero` | output | 1 | Bằng 1 khi kết quả bằng 0 |

| `op` | Phép toán | Biểu thức |
| :--- | :--- | :--- |
| `000` | ADD | `a + b` |
| `001` | SUB | `a - b` |
| `010` | AND | `a & b` |
| `011` | OR | `a \| b` |
| `100` | XOR | `a ^ b` |
| `101` | NOT A | `~a` |
| `110` | SHL | `a << 1` |
| `111` | SHR | `a >> 1` |

Đường dữ liệu có 2 tầng thanh ghi, nên kết quả xuất hiện sau 2 cạnh clock:

```text
a, b, op ──> [a_r, b_r, op_r: 19 FF] ──> ALU tổ hợp ──> [y, zero: 9 FF] ──> y, zero
```

Khi reset, `y = 0` và `zero = 1`. Vì vậy FF `zero` cần một scan cell có chức năng set (`SFF1` / `sdfstp_2`), khác 27 FF còn lại.

## 3. Schematic

Hai sơ đồ dưới đây là **sơ đồ nguyên lý vẽ lại theo cấu trúc phân cấp** để dễ đọc. Chúng không phải netlist phẳng mà Yosys sinh ra, nên số cổng và cách nối khác [syn/alu8_netlist.v](syn/alu8_netlist.v).

ALU gồm 1 bộ giải mã `op` dùng chung và 8 lát cắt 1 bit giống nhau.

### 3.1. Bộ giải mã phép toán (`op_decoder`)

Đổi 3 bit `op_r` thành các tín hiệu chọn `sel_*` và tín hiệu `sub`.

### 3.2. Lát cắt 1 bit (`alu_bit`)

Mỗi lát gồm FF `a_r`, `b_r`, bộ cộng/trừ, các cổng logic, mux AND-OR và FF `y`.

## 4. Luồng thực hiện

```mermaid
flowchart TD
    RTL[rtl/alu.v] --> SIM[Mô phỏng RTL]
    RTL --> GEN[Yosys generic]
    RTL --> SKY[Yosys SKY130]
    GEN --> PARSE[netlist_parser.py]
    PARSE --> ATPG[PODEM ATPG]
    ATPG --> PAT[atpg_patterns.txt]
    GEN --> SCANG[Chèn scan generic]
    PAT --> ASIM[Mô phỏng ATPG Full-Scan]
    SCANG --> ASIM
    SCANG --> LBIST[LBIST Verilog + Coverage + Aliasing]
    SKY --> SCANS[Chèn scan SKY130]
    PAT --> GLS[SKY130 Gate-Level Sim]
    SCANS --> GLS
    SCANS --> STA[OpenSTA: functional & scan shift]
```

## 5. Cấu trúc thư mục

```text
.
├── rtl/
│   ├── alu.v, tb_alu.v                # RTL và testbench chức năng
├── syn/
│   ├── synth_generic.ys, synth.tcl    # Script Yosys (generic, SKY130)
│   ├── alu8_netlist.v                 # Netlist generic
│   └── alu_sky130.v                   # Netlist SKY130
├── scan/
│   ├── insert_scan_generic.py         # Chèn scan vào netlist generic
│   ├── insert_scan_sky130.py          # Chèn scan vào netlist SKY130
│   ├── stdcells.v                     # Model cổng, SFF, SFF1
│   ├── tb_scan.v                      # Test liên tục scan chain
│   ├── tb_atpg_scan.v                 # Scan test: shift-in -> capture -> check -> shift-out
│   ├── alu8_scan.v                    # Netlist scan generic (chuẩn)
│   ├── alu8_scan_stuck-at-0.v         # Chèn 1 lỗi
│   ├── alu8_scan_stuck-at-fault.v     # Chèn 3 lỗi
│   └── alu_scan_sky130.v              # Netlist scan SKY130
├── dft/
│   ├── netlist_parser.py              # Đọc netlist, bung bus, trích xuất 4 scan chain
│   ├── fault_sim.py                   # Mô phỏng lỗi stuck-at
│   ├── podem_atpg.py                  # ATPG theo PODEM, xuất 28-bit PPI & y_exp/zero_exp
│   └── atpg_patterns.txt              # 33 pattern full-scan đã xuất
├── LBIST/
│   ├── LBIST_top.v                    # LFSR, FSM, MISR, so sánh golden
│   ├── tb_LBIST.v                     # Testbench LBIST
│   ├── lbist_coverage.py              # Coverage khớp phần cứng LFSR/MISR
│   └── check_aliasing.py              # Kiểm tra aliasing của MISR 16-bit
├── schematic/                         # Sơ đồ nguyên lý (.svg)
├── sta/
│   ├── func.sdc, run_func.tcl         # Chế độ functional
│   └── scan_shift.sdc, run_scan.tcl   # Chế độ scan shift
└── log/                               # Log và waveform (.vcd)
```

## 6. Cài đặt công cụ

* **Icarus Verilog (`iverilog`, `vvp`)** — Mô phỏng RTL, generic và gate-level
* **Yosys** — Tổng hợp logic
* **Python 3** — Chèn scan, parser, PODEM ATPG, LBIST analysis
* **OpenSTA** — Phân tích timing
* **SkyWater PDK (`sky130A`)** — Cần export biến `PDK_ROOT`

## 7. Hướng dẫn chạy và log dẫn chứng

**Mọi lệnh đều chạy từ thư mục gốc của project:**

```bash
cd ~/DFT_ALU8bit
mkdir -p log

# 1. Parse netlist & trích xuất đúng 4 scan chain (mỗi chain len=7)
python3 dft/netlist_parser.py | tee log/netlist_parse.log

# 2. Chạy PODEM ATPG (seed=42) và xuất dft/atpg_patterns.txt
python3 dft/podem_atpg.py | tee log/podem_atpg.log

# 3. Mô phỏng ATPG Full Scan trên mạch sạch (Golden) -> PASS=33 | FAIL=0
iverilog -o sim_atpg_scan scan/stdcells.v scan/alu8_scan.v scan/tb_atpg_scan.v
vvp sim_atpg_scan | tee log/atpg_scan_golden.log

# 4. Mô phỏng ATPG Full Scan trên mạch lỗi Stuck-at / Multi-fault -> báo MISMATCH
iverilog -o sim_atpg_scan_multi scan/stdcells.v scan/alu8_scan_stuck-at-fault.v scan/tb_atpg_scan.v
vvp sim_atpg_scan_multi | tee log/atpg_scan_multifault.log

# 5. Đo Fault Coverage LBIST khớp phần cứng & kiểm tra Aliasing của MISR 16-bit
python3 LBIST/lbist_coverage.py | tee log/lbist_coverage.log
python3 LBIST/check_aliasing.py | tee log/lbist_aliasing.log

# 6. Mô phỏng phần cứng LBIST_top.v bằng tb_LBIST.v (Golden vs. Faulty)
iverilog -o sim_lbist_golden \
  scan/stdcells.v \
  scan/alu8_scan.v \
  LBIST/LBIST_top.v \
  LBIST/tb_LBIST.v
vvp sim_lbist_golden | tee log/lbist_verilog_golden.log

iverilog -o sim_lbist_fault \
  scan/stdcells.v \
  scan/alu8_scan_stuck-at-fault.v \
  LBIST/LBIST_top.v \
  LBIST/tb_LBIST.v
vvp sim_lbist_fault | tee log/lbist_verilog_fault.log

# 7. Chèn scan SKY130 & chạy Gate-Level Simulation -> PASS=33 | FAIL=0
python3 scan/insert_scan_sky130.py 2>&1 | tee log/insert_scan_sky130.log
iverilog -DFUNCTIONAL -DUNIT_DELAY="#1" \
  -o sim_sky130_gl \
  $PDK_ROOT/sky130A/libs.ref/sky130_fd_sc_hd/verilog/primitives.v \
  $PDK_ROOT/sky130A/libs.ref/sky130_fd_sc_hd/verilog/sky130_fd_sc_hd.v \
  scan/alu_scan_sky130.v \
  scan/tb_atpg_scan.v
vvp sim_sky130_gl | tee log/sky130_gl_sim.log
```

### Kiểm tra nhanh tổng hợp toàn bộ log

```bash
grep -E "Total gates|Total faults|Fault Coverage|SUMMARY:|Golden MISR|Tested faults|Signature" \
  log/netlist_parse.log \
  log/podem_atpg.log \
  log/atpg_scan_golden.log \
  log/atpg_scan_multifault.log \
  log/lbist_aliasing.log \
  log/lbist_verilog_golden.log \
  log/lbist_verilog_fault.log \
  log/sky130_gl_sim.log
```

Kết quả đầu ra thực tế:

```text
log/netlist_parse.log:Total gates: 227
log/podem_atpg.log:Total gates:  227
log/podem_atpg.log:Total faults: 548
log/podem_atpg.log:Fault Coverage:          100.00%
log/atpg_scan_golden.log:=== SUMMARY: TOTAL=33 | PASS=33 | FAIL=0 ===
log/atpg_scan_multifault.log:=== SUMMARY: TOTAL=33 | PASS=25 | FAIL=8 ===
log/lbist_aliasing.log:Golden MISR-16 Signature = 16'h1344
log/lbist_aliasing.log:Tested faults: 100 | Detected: 39 | Aliased/Masked: 61
log/lbist_verilog_golden.log:Signature = 16'h28a9
log/lbist_verilog_fault.log:Signature = 16'h9177
log/sky130_gl_sim.log:=== SUMMARY: TOTAL=33 | PASS=33 | FAIL=0 ===
```

### Lưu ý khi chạy Gate-Level Simulation (SKY130)

Khi biên dịch với cờ `-DUNIT_DELAY="#1"`, mọi cell Flip-Flop trong thư viện `sky130_fd_sc_hd` mất `1 ns` sau cạnh lên clock để cập nhật ngõ ra `Q`. Do đó trong `scan/tb_atpg_scan.v`, thời gian chờ lấy mẫu sau `@(posedge clk)` đã được nới từ `#1;` lên **`#3;`** để tránh xung đột sự kiện (event-scheduling race condition) và đảm bảo đạt **PASS=33 | FAIL=0**.

## 8. Mô phỏng lỗi stuck-at

| Trường hợp | Số lỗi | LBIST signature | Kết quả ATPG Scan | Kết luận |
| :--- | :--- | :--- | :--- | :--- |
| Netlist chuẩn | 0 | `16'h28a9` (PASS) | `TOTAL=33 \| PASS=33 \| FAIL=0` | Đạt chuẩn |
| Một lỗi (`alu8_scan_stuck-at-0.v`) | 1 | `16'hecdb` (FAIL) | Báo `MISMATCH` | Phát hiện được |
| Nhiều lỗi (`alu8_scan_stuck-at-fault.v`) | 3 | `16'h9177` (FAIL) | `TOTAL=33 \| PASS=25 \| FAIL=8` | Phát hiện được |

### Hạn chế còn tồn tại

* **ATPG** vẫn chạy trên netlist trước scan, lỗi chỉ đặt trên net, chưa xét riêng từng nhánh fanout (stem vs. branch) và chưa mô hình hóa lỗi trên chân `SI`, `SE` của scan cell.
* **STA** mới chạy ở một góc (corner `tt_025C_1v80`) và trước layout (ideal clock, chưa có ký sinh đường dây).

## 9. Hướng phát triển

* Mở rộng mô hình lỗi trong `dft/fault_sim.py` để xét riêng từng nhánh fanout và lỗi trên mạch scan (`SI`, `SE`).
* Thêm mô hình lỗi transition (at-speed) và chạy STA đa corner (`ss`, `ff`).
* Triển khai physical design hoàn chỉnh (ví dụ OpenLane).