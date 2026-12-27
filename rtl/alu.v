module alu8 (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] a,
    input  wire [7:0] b,
    input  wire [2:0] op,
    output reg  [7:0] y,
    output reg        zero
);
    reg [7:0] a_r, b_r;
    reg [2:0] op_r;
    reg [7:0] alu_out;

    // Input registers (19 FFs)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_r  <= 8'd0;
            b_r  <= 8'd0;
            op_r <= 3'd0;
        end else begin
            a_r  <= a;
            b_r  <= b;
            op_r <= op;
        end
    end

    // Combinational ALU logic
    always @(*) begin
        case (op_r)
            3'b000: alu_out = a_r + b_r;          // ADD
            3'b001: alu_out = a_r - b_r;          // SUB
            3'b010: alu_out = a_r & b_r;          // AND
            3'b011: alu_out = a_r | b_r;          // OR
            3'b100: alu_out = a_r ^ b_r;          // XOR
            3'b101: alu_out = ~a_r;               // NOT A
            3'b110: alu_out = a_r << 1;           // SHL
            3'b111: alu_out = a_r >> 1;           // SHR
            default: alu_out = 8'd0;
        endcase
    end

    // Output registers (9 FFs)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            y    <= 8'd0;
            zero <= 1'b1;
        end else begin
            y    <= alu_out;
            zero <= (alu_out == 8'd0);
        end
    end
endmodule