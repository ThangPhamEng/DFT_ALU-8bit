create_clock -name clk -period 10.0 [get_ports clk]
set_case_analysis 0 [get_ports scan_en]

set_false_path -from [get_ports scan_in*]
set_false_path -to   [get_ports scan_out*]

set_input_delay  2.0 -clock clk [get_ports {a* b* op* rst_n}]
set_output_delay 2.0 -clock clk [get_ports {y* zero}]
set_clock_uncertainty 0.2 [get_clocks clk]