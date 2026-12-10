`default_nettype none
// Status input mux: the next status. LDSTAT loads the selected bytes;
// otherwise PRIOR loads STATUS<7:0>, SETBIT-/RSTBIT-STAT change one bit,
// each enabled flag takes its ALU value, and the add/subtract class loads
// the nibble carries. Bits 13-15 and 23 are never stored.
//   FE {S, M, L, Z, V, N, C}
module am29332_status_next (
    input  wire [31:0] ST,
    input  wire [31:0] Y,
    input  wire [31:0] R,
    input  wire [31:0] BM,
    input  wire [4:0]  MSB,
    input  wire        LDST,
    input  wire        PRE,
    input  wire [4:0]  PRV,
    input  wire [1:0]  STB,
    input  wire [4:0]  BITPOS,
    input  wire [6:0]  FE,
    input  wire        FC, FV, FL, FMF, FS,
    input  wire        ZM, ZV,
    input  wire [31:0] ZSEL,
    input  wire [1:0]  NM,
    input  wire        NV,
    input  wire        NCE,
    input  wire [7:0]  NCV,
    output reg  [31:0] SN
);
    localparam [31:0] RO = 32'h0080E000;
    wire zf = ZM ? ZV : ((Y & ZSEL) == 32'd0);
    wire nf = (NM == 2'd0) ? Y[MSB] : (NM == 2'd1) ? Y[31] : NV;
    always @* begin
        if (LDST) SN = (R & BM) | (ST & ~BM);
        else begin
            SN = ST;
            if (PRE) SN[7:0] = {3'd0, PRV};
            if (STB == 2'd1) SN = SN | (32'd1 << BITPOS);
            if (STB == 2'd2) SN = SN & ~(32'd1 << BITPOS);
            if (FE[0]) SN[16] = FC;
            if (FE[1]) SN[17] = nf;
            if (FE[2]) SN[18] = FV;
            if (FE[3]) SN[19] = zf;
            if (FE[4]) SN[20] = FL;
            if (FE[5]) SN[21] = FMF;
            if (FE[6]) SN[22] = FS;
            if (NCE) SN[31:24] = NCV;
        end
        SN = SN & ~RO;
    end
endmodule
