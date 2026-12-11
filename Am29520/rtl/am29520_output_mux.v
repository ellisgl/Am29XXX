`default_nettype none
// Am29520/Am29521 output multiplexer (Figure 3): S1 S0 = 00 B2, 01 B1, 10 A2,
// 11 A1; the Y port is enabled while OE is LOW.
module am29520_output_mux (
    input  wire [1:0] S,
    input  wire       OE_n,
    input  wire [7:0] A1, A2, B1, B2,
    output reg  [7:0] Y,
    output wire       Y_oe
);
    always @* case (S)
        2'd0: Y = B2;
        2'd1: Y = B1;
        2'd2: Y = A2;
        default: Y = A1;
    endcase
    assign Y_oe = !OE_n;
endmodule
