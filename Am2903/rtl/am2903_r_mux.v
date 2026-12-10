`default_nettype none
// Am2903 R multiplexer (Table 1): the A port of the RAM or the DA inputs.
module am2903_r_mux (
    input  wire       EA,
    input  wire [3:0] RAM_A,
    input  wire [3:0] DA,
    output wire [3:0] R
);
    assign R = EA ? DA : RAM_A;
endmodule
