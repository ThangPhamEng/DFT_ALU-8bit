`timescale 1ns/1ps
module tb_alu8;
    reg clk = 0, rst_n = 0;
    reg [7:0] a, b;
    reg [2:0] op;
    wire [7:0] y;
    wire zero;

    alu8 dut (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .op(op), .y(y), .zero(zero));
    always #5 clk = ~clk;

    task check_op(input [7:0] ta, input [7:0] tb, input [2:0] top, input [7:0] exp);
        begin
            a = ta; b = tb; op = top;
            @(posedge clk); // latch input
            @(posedge clk); // latch output
            #1;
            if (y !== exp) $display("FAIL op=%b a=%h b=%h got=%h exp=%h", top, ta, tb, y, exp);
            else           $display("PASS op=%b a=%h b=%h y=%h zero=%b", top, ta, tb, y, zero);
        end
    endtask

    initial begin
        #12 rst_n = 1;
        check_op(8'h15, 8'h0A, 3'b000, 8'h1F);
        check_op(8'h15, 8'h05, 3'b001, 8'h10);
        check_op(8'hF0, 8'h3C, 3'b010, 8'h30);
        check_op(8'hF0, 8'h0F, 3'b011, 8'hFF);
        check_op(8'hAA, 8'h55, 3'b100, 8'hFF);
        check_op(8'h0F, 8'h00, 3'b101, 8'hF0);
        check_op(8'h05, 8'h00, 3'b110, 8'h0A);
        check_op(8'h0A, 8'h00, 3'b111, 8'h05);
        check_op(8'h05, 8'h05, 3'b001, 8'h00); // check zero flag
        $finish;
    end
endmodule