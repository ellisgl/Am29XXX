`default_nettype none
// Am2921 polarity control and three-state outputs: POL LOW gives active-HIGH
// outputs, POL HIGH active-LOW; enabled while OE1 and OE2 are both LOW.
module am2921_output (
    input  wire       POL,
    input  wire       OE1_n,
    input  wire       OE2_n,
    input  wire [7:0] DEC,
    output wire [7:0] Y,
    output wire       Y_oe
);
    assign Y    = DEC ^ {8{POL}};
    assign Y_oe = !OE1_n && !OE2_n;
endmodule
