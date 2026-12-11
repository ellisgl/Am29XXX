`default_nettype none
// Am29818 D-port output enable flip-flop: on each DCLK edge it loads MODE AND
// SDI, so the shadow register drives D0-D7 after a "hold" clock.
module am29818_output_enable (
    input  wire DCLK,
    input  wire MODE,
    input  wire SDI,
    output reg  DOE
);
    always @(posedge DCLK) DOE <= MODE && SDI;
endmodule
