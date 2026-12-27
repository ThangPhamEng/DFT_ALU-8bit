set lib "$::env(PDK_ROOT)/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
read_liberty $lib
read_verilog scan/alu_scan_sky130.v
link_design alu8
read_sdc sta/scan_shift.sdc

puts "================ SCAN SHIFT MODE ================"
report_checks -path_delay max -digits 3
report_checks -path_delay min -fields {slew cap input_pins nets} -digits 3
report_wns
report_tns