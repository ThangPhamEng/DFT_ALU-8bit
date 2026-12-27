module lbist_top #(
    parameter CHAIN_LEN  = 7,
    parameter N_PATTERNS = 64
)(
    input  wire        clk,
    input  wire        rst_n,
    input  wire        bist_start,
    output reg         bist_done,
    output wire [15:0] signature
);
    reg [15:0] lfsr, misr;
    reg        scan_en;
    reg [2:0]  shift_cnt;
    reg [7:0]  pat_cnt;
    wire [3:0] scan_out;
    wire [7:0] y;
    wire       zero;

    localparam IDLE = 2'd0, SHIFT = 2'd1, CAPTURE = 2'd2, DONE = 2'd3;
    reg [1:0] state;

    wire lfsr_fb = lfsr[15] ^ lfsr[13] ^ lfsr[12] ^ lfsr[10];
    wire misr_fb = misr[15] ^ misr[13] ^ misr[12] ^ misr[10];

    assign signature = misr;

    alu8 dut (
        .clk      (clk),
        .rst_n    (rst_n),
        .a        (8'd0),
        .b        (8'd0),
        .op       (3'd0),
        .y        (y),
        .zero     (zero),
        .scan_en  (scan_en),
        .scan_in  (lfsr[3:0]),
        .scan_out (scan_out)
    );

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state     <= IDLE;
            lfsr      <= 16'hACE1;
            misr      <= 16'h0000;
            scan_en   <= 1'b0;
            shift_cnt <= 3'd0;
            pat_cnt   <= 8'd0;
            bist_done <= 1'b0;
        end else begin
            case (state)
                IDLE: begin
                    bist_done <= 1'b0;
                    if (bist_start) begin
                        lfsr      <= 16'hACE1;
                        misr      <= 16'h0000;
                        shift_cnt <= 3'd0;
                        pat_cnt   <= 8'd0;
                        scan_en   <= 1'b1;
                        state     <= SHIFT;
                    end
                end
                SHIFT: begin
                    lfsr <= {lfsr[14:0], lfsr_fb};
                    misr <= {misr[14:0], misr_fb} ^ {12'd0, scan_out};
                    if (shift_cnt == CHAIN_LEN - 1) begin
                        shift_cnt <= 3'd0;
                        scan_en   <= 1'b0;
                        state     <= CAPTURE;
                    end else begin
                        shift_cnt <= shift_cnt + 1'b1;
                    end
                end
                CAPTURE: begin
                    if (pat_cnt == N_PATTERNS - 1) begin
                        state     <= DONE;
                        bist_done <= 1'b1;
                    end else begin
                        pat_cnt <= pat_cnt + 1'b1;
                        scan_en <= 1'b1;
                        state   <= SHIFT;
                    end
                end
                DONE: bist_done <= 1'b1;
            endcase
        end
    end
endmodule