`default_nettype none
// Am29516 / Am29517 output multiplexer and port enables: P carries the MSP
// (MSPSEL LOW) or the LSP (HIGH) under OEP; the Y port carries the LSP under
// OEL.
module am29516_output_mux (
    input  wire [15:0] MSP,
    input  wire [15:0] LSP,
    input  wire        MSPSEL,
    input  wire        OEP_n,
    input  wire        OEL_n,
    output wire [15:0] P,
    output wire        P_oe,
    output wire [15:0] Y_out,
    output wire        Y_oe
);
    assign P     = MSPSEL ? LSP : MSP;
    assign P_oe  = !OEP_n;
    assign Y_out = LSP;
    assign Y_oe  = !OEL_n;
endmodule
