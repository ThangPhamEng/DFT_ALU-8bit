module lbist_top #(
    parameter integer NUM_PATTERNS = 64,
    parameter integer CHAIN_LEN    = 7,              // 28 FFs / 4 scan chains
    parameter [15:0]  GOLDEN_SIG   = 16'h28a9        // Cập nhật sau lần chạy Golden
) (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        bist_start,
    output reg         bist_done,
    output reg         bist_pass,
    output wire        bist_fail,
    output reg  [15:0] signature
);
    localparam ST_IDLE        = 3'd0;
    localparam ST_SHIFT_IN    = 3'd1;
    localparam ST_CAPTURE     = 3'd2;
    localparam ST_FINAL_SHIFT = 3'd3;
    localparam ST_COMPARE     = 3'd4;
    localparam ST_DONE        = 3'd5;

    reg [2:0]  state;
    reg [15:0] pat_cnt;
    reg [3:0]  shift_cnt;

    // 16-bit LFSR: x^16 + x^14 + x^13 + x^11 + 1
    reg [15:0] lfsr;
    wire lfsr_fb = lfsr[15] ^ lfsr[13] ^ lfsr[12] ^ lfsr[10];

    // 16-bit MISR
    reg [15:0] misr;
    wire misr_fb = misr[15] ^ misr[13] ^ misr[12] ^ misr[10];

    reg        scan_en;
    wire [3:0] scan_in  = lfsr[3:0];
    wire [3:0] scan_out;
    wire [7:0] a = lfsr[7:0];
    wire [7:0] b = lfsr[15:8];
    wire [2:0] op = lfsr[10:8];
    wire [7:0] y;
    wire       zero;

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

    assign bist_fail = bist_done & ~bist_pass;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state     <= ST_IDLE;
            lfsr      <= 16'hACE1;
            misr      <= 16'h0000;
            pat_cnt   <= 16'd0;
            shift_cnt <= 4'd0;
            scan_en   <= 1'b0;
            bist_done <= 1'b0;
            bist_pass <= 1'b0;
            signature <= 16'h0000;
        end else begin
            case (state)
                ST_IDLE: begin
                    bist_done <= 1'b0;
                    bist_pass <= 1'b0;
                    scan_en   <= 1'b0;
                    if (bist_start) begin
                        lfsr      <= 16'hACE1;
                        misr      <= 16'h0000;
                        pat_cnt   <= 16'd0;
                        shift_cnt <= 4'd0;
                        scan_en   <= 1'b1;
                        state     <= ST_SHIFT_IN;
                    end
                end

                ST_SHIFT_IN: begin
                    scan_en <= 1'b1;
                    lfsr    <= {lfsr[14:0], lfsr_fb};
                    misr    <= {misr[14:0], misr_fb} ^ {12'b0, scan_out};

                    if (shift_cnt == CHAIN_LEN - 1) begin
                        shift_cnt <= 4'd0;
                        scan_en   <= 1'b0;
                        state     <= ST_CAPTURE;
                    end else begin
                        shift_cnt <= shift_cnt + 4'd1;
                    end
                end

                ST_CAPTURE: begin
                    scan_en <= 1'b0;
                    if (pat_cnt == NUM_PATTERNS - 1) begin
                        shift_cnt <= 4'd0;
                        scan_en   <= 1'b1;
                        state     <= ST_FINAL_SHIFT;
                    end else begin
                        pat_cnt   <= pat_cnt + 16'd1;
                        shift_cnt <= 4'd0;
                        scan_en   <= 1'b1;
                        state     <= ST_SHIFT_IN;
                    end
                end

                ST_FINAL_SHIFT: begin
                    scan_en <= 1'b1;
                    misr    <= {misr[14:0], misr_fb} ^ {12'b0, scan_out};
                    if (shift_cnt == CHAIN_LEN - 1) begin
                        scan_en   <= 1'b0;
                        signature <= {misr[14:0], misr_fb} ^ {12'b0, scan_out};
                        state     <= ST_COMPARE;
                    end else begin
                        shift_cnt <= shift_cnt + 4'd1;
                    end
                end

                ST_COMPARE: begin
                    bist_pass <= (signature == GOLDEN_SIG);
                    bist_done <= 1'b1;
                    state     <= ST_DONE;
                end

                ST_DONE: begin
                    scan_en <= 1'b0;
                    if (!bist_start) begin
                        state <= ST_IDLE;
                    end
                end

                default: state <= ST_IDLE;
            endcase
        end
    end
endmodule