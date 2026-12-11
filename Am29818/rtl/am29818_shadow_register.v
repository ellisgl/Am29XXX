`default_nettype none
// Am29818 shadow register (datasheet "Shadow Register" figure): eight
// flip-flops on DCLK, each behind a mux. MODE LOW shifts (S0 <- SDI, Si <-
// Si-1); MODE HIGH loads the Y port, unless SDI is also HIGH, when the
// "LOGIC" block gates DCLK off and the register holds. SDO is S7 with MODE
// LOW, SDI with MODE HIGH.
module am29818_shadow_register (
    input  wire       DCLK,
    input  wire       MODE,
    input  wire       SDI,
    input  wire [7:0] Y,            // the Y port (pipeline output or external)
    output reg  [7:0] S,
    output wire       SDO
);
    always @(posedge DCLK)
        if (!MODE) S <= {S[6:0], SDI};
        else if (!SDI) S <= Y;
    assign SDO = MODE ? SDI : S[7];
endmodule
