`default_nettype none
// Am2956/2957 three-state outputs: the latch data on Y (inverted on the
// Am2957, INV), enabled while OE is LOW.
module am2956_output #(parameter INV = 0) (
    input  wire       OE_n,
    input  wire [7:0] Q,
    output wire [7:0] Y,
    output wire       Y_oe
);
    assign Y    = INV ? ~Q : Q;
    assign Y_oe = !OE_n;
endmodule
