module _NOT_ (input A, output Y); assign Y = ~A; endmodule
module _AND_ (input A, B, output Y); assign Y = A & B; endmodule
module _OR_  (input A, B, output Y); assign Y = A | B; endmodule
module _XOR_ (input A, B, output Y); assign Y = A ^ B; endmodule

module SFF (
    input  wire C, R, D, SI, SE,
    output reg  Q
);
    always @(posedge C or negedge R) begin
        if (!R) Q <= 1'b0;
        else    Q <= SE ? SI : D;
    end
endmodule

module SFF1 (
    input  wire C, R, D, SI, SE,
    output reg  Q
);
    always @(posedge C or negedge R) begin
        if (!R) Q <= 1'b1;
        else    Q <= SE ? SI : D;
    end
endmodule