`timescale 1ns/1ps

module tb_lbist;
    reg         clk;
    reg         rst_n;
    reg         bist_start;
    wire        bist_done;
    wire        bist_pass;
    wire        bist_fail;
    wire [15:0] signature;

    // Cập nhật GOLDEN_SIG sau lần chạy Golden đầu tiên
    lbist_top #(
        .NUM_PATTERNS(64),
        .CHAIN_LEN(7),
        .GOLDEN_SIG(16'h28a9)
    ) u_lbist (
        .clk(clk),
        .rst_n(rst_n),
        .bist_start(bist_start),
        .bist_done(bist_done),
        .bist_pass(bist_pass),
        .bist_fail(bist_fail),
        .signature(signature)
    );

    initial clk = 0;
    always #5 clk = ~clk;

    initial begin
        $dumpfile("log/lbist_sim.vcd");
        $dumpvars(0, tb_lbist);

        rst_n      = 0;
        bist_start = 0;
        #20 rst_n  = 1;
        #10 bist_start = 1;
        #10 bist_start = 0;

        wait (bist_done == 1'b1);
        #10;
        $display("=== LBIST RESULT ===");
        $display("Signature = 16'h%04h", signature);
        if (bist_pass)
            $display("STATUS    = PASS (matches GOLDEN_SIG)");
        else
            $display("STATUS    = FAIL (signature mismatch!)");
        $finish;
    end
endmodule