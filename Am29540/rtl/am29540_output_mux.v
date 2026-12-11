`default_nettype none
// Am29540 address select and output (Figure 3): AS3-AS2 pick the complex data,
// coefficient or RVI counters; the ODD/EVEN pin gives KNZ/KZ for AS 12-15.
// The address port is enabled by OE alone (also during RESET/LOAD).
module am29540_output_mux (
    input  wire [1:0]  AS_HI,       // AS3 AS2
    input  wire        OE_n,
    input  wire [15:0] DATA,
    input  wire [15:0] COEF,
    input  wire [15:0] RVI,
    input  wire        ODD,
    input  wire        KNZ,
    output wire [15:0] A_out,
    output wire        A_oe,
    output wire        ODD_KNZ
);
    assign A_out   = AS_HI[1] ? (AS_HI[0] ? RVI : COEF) : DATA;
    assign A_oe    = !OE_n;
    assign ODD_KNZ = &AS_HI ? KNZ : ODD;
endmodule
