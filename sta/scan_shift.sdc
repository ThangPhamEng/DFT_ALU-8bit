create_clock -name clk -period 50.0 [get_ports clk]
set_case_analysis 1 [get_ports scan_en]

set_input_delay  5.0 -clock clk [get_ports scan_in*]
set_output_delay 5.0 -clock clk [get_ports scan_out*]
set_input_delay  5.0 -clock clk [get_ports scan_en]
set_clock_uncertainty 0.25 [get_clocks clk]

set_false_path -from [get_ports {a* b* op*}]
set_false_path -to   [get_ports {y* zero}]