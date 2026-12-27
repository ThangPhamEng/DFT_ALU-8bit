`timescale 1ns/1ps

module tb_atpg_scan;
    reg        clk;
    reg        rst_n;
    reg  [7:0] a, b;
    reg  [2:0] op;
    wire [7:0] y;
    wire       zero;

    reg        scan_en;
    reg  [3:0] scan_in;
    wire [3:0] scan_out;

    localparam CHAIN_LEN = 7; // 28 Flip-Flops / 4 scan chains

    alu8 dut (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .op(op),
        .y(y),
        .zero(zero),
        .scan_en(scan_en),
        .scan_in(scan_in),
        .scan_out(scan_out)
    );

    initial clk = 0;
    always #5 clk = ~clk;

    integer fd, rc, pat_idx, cyc;
    reg [7:0] a_vec, b_vec, y_exp;
    reg [2:0] op_vec;
    reg       zero_exp;
    reg [6:0] captured_chain [0:3];
    reg [8*128-1:0] line;

    initial begin
        $dumpfile("log/atpg_scan_sim.vcd");
        $dumpvars(0, tb_atpg_scan);

        rst_n   = 0;
        scan_en = 0;
        scan_in = 4'b0000;
        a = 0; b = 0; op = 0;
        #20 rst_n = 1;

        fd = $fopen("dft/atpg_patterns.txt", "r");
        if (fd == 0) begin
            $display("ERROR: Cannot open dft/atpg_patterns.txt");
            $finish;
        end

        rc = $fgets(line, fd); // Bỏ dòng comment header
        pat_idx = 0;
        $display("=== ATPG FULL SCAN TEST (SHIFT-IN -> CAPTURE -> SHIFT-OUT) ===");

        while (!$feof(fd)) begin
            rc = $fscanf(fd, "%h %h %h %h %b\n", a_vec, b_vec, op_vec, y_exp, zero_exp);
            if (rc == 5) begin
                // PHA 1: SHIFT-IN
                scan_en = 1'b1;
                for (cyc = 0; cyc < CHAIN_LEN; cyc = cyc + 1) begin
                    scan_in = {cyc[0], ~cyc[0], cyc[0], ~cyc[0]};
                    @(posedge clk);
                end

                // PHA 2: CAPTURE
                scan_en = 1'b0;
                a  = a_vec;
                b  = b_vec;
                op = op_vec;
                @(posedge clk);
                @(posedge clk);

                // PHA 3: SHIFT-OUT
                scan_en = 1'b1;
                scan_in = 4'b0000;
                for (cyc = 0; cyc < CHAIN_LEN; cyc = cyc + 1) begin
                    captured_chain[0][cyc] = scan_out[0];
                    captured_chain[1][cyc] = scan_out[1];
                    captured_chain[2][cyc] = scan_out[2];
                    captured_chain[3][cyc] = scan_out[3];
                    @(posedge clk);
                end

                $display("PAT[%02d]: a=%02h b=%02h op=%01h | y=%02h zero=%b | scan_out_ch[3:0]=%b %b %b %b",
                         pat_idx, a_vec, b_vec, op_vec, y, zero,
                         captured_chain[3], captured_chain[2], captured_chain[1], captured_chain[0]);
                pat_idx = pat_idx + 1;
            end
        end

        $fclose(fd);
        $display("=== COMPLETED %0d ATPG SCAN PATTERNS ===", pat_idx);
        $finish;
    end
endmodule