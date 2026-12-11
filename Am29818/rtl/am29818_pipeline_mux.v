`default_nettype none
// Am29818 pipeline register input mux: the D port (MODE LOW) or the shadow
// register (MODE HIGH).
module am29818_pipeline_mux (
    input  wire       MODE,
    input  wire [7:0] D,
    input  wire [7:0] S,
    output wire [7:0] PD
);
    assign PD = MODE ? S : D;
endmodule
