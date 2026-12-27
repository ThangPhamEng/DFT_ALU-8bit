`timescale 1ns/1ps
module tb_lbist;
    reg clk = 0, rst_n = 0, bist_start = 0;
    wire bist_done;
    wire [15:0] signature;

    lbist_top #(.CHAIN_LEN(7), .N_PATTERNS(64)) dut (
        .clk        (clk),
        .rst_n      (rst_n),
        .bist_start (bist_start),
        .bist_done  (bist_done),
        .signature  (signature)
    );

    always #5 clk = ~clk;

    initial begin
        $dumpfile("log/lbist.vcd");
        $dumpvars(0, tb_lbist);

        #12 rst_n = 1;
        #10 bist_start = 1;
        #10 bist_start = 0;
        wait (bist_done);
        #10;
        $display("LBIST DONE! Signature = 16'h%04h", signature);
        $finish;
    end
endmodule