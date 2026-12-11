`default_nettype none
// Am29540 complex data address counters, AS 0-7 (read from the flow graphs):
// span s = N/R^(P+1) with PSD_n HIGH, R^P with PSD_n LOW; in-place address q
// (AS 0-3) is (B/s)*R*s + B%s + q*s, alternate address q (AS 4-7) is
// B + q*N/R. The offset is OR'ed above the transform length. Also the
// butterfly split G = B/s, J = B%s and log2 s for the coefficient counters.
module am29540_data_address (
    input  wire [2:0]  AS,
    input  wire        RADIX4,
    input  wire        PSD_n,
    input  wire [4:0]  LG,
    input  wire [3:0]  P,
    input  wire [15:0] B,
    input  wire [15:0] OFFC,
    output wire [15:0] ADDR,
    output wire [15:0] A0,          // in-place address 0, without offset
    output wire [15:0] G,
    output wire [15:0] J,
    output wire [4:0]  KS
);
    wire [4:0]  r  = RADIX4 ? 5'd2 : 5'd1;
    wire [4:0]  rp = RADIX4 ? {P, 1'b0} : {1'b0, P};
    assign KS = PSD_n ? LG - r - rp : rp;
    assign G = B >> KS;
    assign J = B & ~(16'hFFFF << KS);
    wire [15:0] mask = ~(16'hFFFF << LG);
    wire [15:0] base = (G << (KS + r)) | J;
    wire [15:0] q    = {14'd0, AS[1:0]};
    wire [15:0] inpl = (base + (q << KS)) & mask;
    wire [15:0] alt  = (B + (q << (LG - r))) & mask;
    assign A0   = base & mask;
    assign ADDR = (AS[2] ? alt : inpl) | (OFFC & ~mask);
endmodule
