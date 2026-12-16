`default_nettype none
// Am29540 coefficient address counters, AS 8-11: the exponent c of
// W_N = e^(-j2pi/N) for the butterfly, read from the flow graphs:
//   DIF, PSD_n HIGH: J * R^P       DIF, PSD_n LOW: rev_(S-1-P)(G) * R^P
//   DIT, PSD_n HIGH: rev_P(G) * s  DIT, PSD_n LOW: J * N/R^(P+1)
// left-justified (address = c * 65536/N): AS 8, 9, 10 give c, 2c, 3c. AS 11
// (shading, "inverted constant address 1") gives 8000h minus the AS 8
// address: N/2 - c, the mirror half of a symmetric weighting half-table
// (1986 Am29500 handbook: the chip "addresses such half tables by
// generating both x and N-x").
module am29540_coefficient_address (
    input  wire [1:0]  AS,
    input  wire        RADIX4,
    input  wire        PSD_n,
    input  wire        DIT,
    input  wire [4:0]  LG,
    input  wire [3:0]  S_M1,
    input  wire [3:0]  P,
    input  wire [15:0] G,
    input  wire [15:0] J,
    input  wire [4:0]  KS,
    output wire [15:0] ADDR
);
    wire [4:0]  r  = RADIX4 ? 5'd2 : 5'd1;
    wire [4:0]  rp = RADIX4 ? {P, 1'b0} : {1'b0, P};
    wire [4:0]  w  = DIT ? {1'b0, P} : {1'b0, S_M1 - P};
    wire [15:0] gr;
    am29540_digit_reverse u_rev (.X(G), .W(w), .RADIX4(RADIX4), .Y(gr));
    reg  [15:0] c;
    always @*
        case ({DIT, PSD_n})
            2'b01:   c = J << rp;
            2'b00:   c = gr << rp;
            2'b11:   c = gr << KS;
            default: c = J << (LG - r - rp);
        endcase
    wire [4:0]  sh = 5'd16 - LG;
    reg  [15:0] m;
    always @*
        case (AS)
            2'd0: m = c;
            2'd1: m = c << 1;
            default: m = c + (c << 1);
        endcase
    wire [15:0] c1 = c << sh;
    assign ADDR = (AS == 2'd3) ? 16'h8000 - c1 : m << sh;
endmodule
