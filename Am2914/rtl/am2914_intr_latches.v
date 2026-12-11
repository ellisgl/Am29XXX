`default_nettype none
// Am2914 interrupt latches and interrupt register (1983 Figure 1).
// With LB LOW each latch is a set/reset pulse catcher: a LOW on P sets it
// (set wins over a clear), a clear from the clear control resets it. With LB
// HIGH the latches are transparent. The register loads the latches on the
// rising CP edge, or 0 for an interrupt being cleared.
// Written as always_latch: read this file as SystemVerilog.
module am2914_intr_latches (
    input  wire       CP,
    input  wire       LB,
    input  wire [7:0] P_n,
    input  wire [7:0] CLR,          // per-interrupt clear (clear control)
    output reg  [7:0] INR
);
    reg [7:0] lat;
    genvar k;
    generate for (k = 0; k < 8; k = k + 1) begin : g
        always_latch
            if (LB || !P_n[k] || CLR[k]) lat[k] = !P_n[k];
    end endgenerate
    always @(posedge CP) INR <= lat & ~CLR;
endmodule
