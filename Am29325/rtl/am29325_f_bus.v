`default_nettype none
// F bus drivers: OE LOW enables F0-F31. In the 16-bit mode F0-F15 (the 16
// LSBs) are enabled while CLK is HIGH and F16-F31 (the 16 MSBs) while CLK is
// LOW.
module am29325_f_bus (
    input  wire CLK,
    input  wire OE_n,
    input  wire S16,
    output wire OE_LO,
    output wire OE_HI
);
    assign OE_LO = !OE_n && (!S16 || CLK);
    assign OE_HI = !OE_n && (!S16 || !CLK);
endmodule
