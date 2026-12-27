`timescale 1ns/1ps
module tb_scan;
    localparam CHAIN_LEN = 7;

    reg        clk = 0;
    reg        rst_n = 0;
    reg        scan_en = 0;
    reg  [3:0] scan_in = 4'b0000;
    wire [3:0] scan_out;
    wire [7:0] y;
    wire       zero;

    // Pattern test cho tung chain (7 bit)
    reg [CHAIN_LEN-1:0] test_pat = 7'b1010110;
    reg [CHAIN_LEN-1:0] captured_out [0:3];
    integer i, c;
    integer errors = 0;

    alu8 dut (
        .clk      (clk),
        .rst_n    (rst_n),
        .a        (8'd0),
        .b        (8'd0),
        .op       (3'd0),
        .y        (y),
        .zero     (zero),
        .scan_en  (scan_en),
        .scan_in  (scan_in),
        .scan_out (scan_out)
    );

    always #5 clk = ~clk;

    initial begin
        $dumpfile("log/scan_sim.vcd");
        $dumpvars(0, tb_scan);

        // 1. Reset he thong
        #12 rst_n = 1;
        @(posedge clk);

        // 2. SHIFT-IN: day 7 bit vao ca 4 scan chain song song
        scan_en = 1'b1;
        for (i = 0; i < CHAIN_LEN; i = i + 1) begin
            scan_in = {4{test_pat[i]}};
            @(posedge clk);
        end

        // 3. SHIFT-OUT: day 7 bit 0 vao de doc toan bo gia tri cu ra
        scan_in = 4'b0000;
        for (i = 0; i < CHAIN_LEN; i = i + 1) begin
            #1;
            for (c = 0; c < 4; c = c + 1) begin
                captured_out[c][i] = scan_out[c];
            end
            @(posedge clk);
        end
        scan_en = 1'b0;

        // 4. Kiem tra tinh lien tuc cua ca 4 chain
        $display("=== SCAN CHAIN CONTINUITY CHECK ===");
        for (c = 0; c < 4; c = c + 1) begin
            if (captured_out[c] === test_pat) begin
                $display("PASS chain[%0d]: in=%b out=%b", c, test_pat, captured_out[c]);
            end else begin
                $display("FAIL chain[%0d]: in=%b out=%b", c, test_pat, captured_out[c]);
                errors = errors + 1;
            end
        end

        if (errors == 0)
            $display("ALL 4 SCAN CHAINS PASSED!");
        else
            $display("SCAN TEST FAILED with %0d errors.", errors);

        $finish;
    end
endmodule