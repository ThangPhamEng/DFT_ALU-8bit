yosys -import

read_verilog rtl/alu.v
hierarchy -check -top alu8
yosys proc; opt; fsm; opt; memory; opt
techmap; opt

# Map Flip-Flop sang SKY130 DFF
dfflibmap -liberty $::env(PDK_ROOT)/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib

# Map logic tổ hợp sang SKY130 standard cells
abc -liberty $::env(PDK_ROOT)/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib

# Xóa bỏ các cell không dùng, giữ netlist sạch cho OpenSTA
clean -purge
write_verilog -noattr -noexpr syn/alu_sky130.v
stat -liberty $::env(PDK_ROOT)/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib