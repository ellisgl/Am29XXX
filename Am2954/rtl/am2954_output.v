`default_nettype none
// Am2954/2955 three-state outputs: the register data on Y (inverted on the
// Am2955, INV), enabled while OE is LOW.
module am2954_output #(parameter INV = 0) (
    input  wire       OE_n,
    input  wire [7:0] Q,
    output wire [7:0] Y,
    output wire       Y_oe
);
    assign Y    = INV ? ~Q : Q;
    assign Y_oe = !OE_n;
endmodule
