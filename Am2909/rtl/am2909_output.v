`default_nettype none
// Am2909 output gating: the OR inputs, then ZERO (LOW forces 0), then the
// three-state buffers (OE). The incrementer reads Y before the buffers.
module am2909_output (
    input  wire [3:0] X,
    input  wire [3:0] ORI,
    input  wire       ZERO_n,
    input  wire       OE_n,
    output wire [3:0] Y,
    output wire       Y_oe
);
    assign Y    = (X | ORI) & {4{ZERO_n}};
    assign Y_oe = !OE_n;
endmodule
