`default_nettype none
// Am29517 16 x 16-bit parallel multiplier (1985 data book): the Am29516
// (../../Am29516/rtl/am29516_core.v) on one clock, with register enables
// ENX (X, XM, RND), ENY (Y, YM, RND) and ENP (MSP and LSP), all active LOW.
module am29517 (
    input  wire        CLK,
    input  wire        ENX_n,
    input  wire        ENY_n,
    input  wire        ENP_n,
    input  wire [15:0] X,
    input  wire        XM,
    input  wire [15:0] Y_in,
    output wire [15:0] Y_out,
    output wire        Y_oe,
    input  wire        YM,
    input  wire        RND,
    input  wire        FA,
    input  wire        FT,
    input  wire        MSPSEL,
    input  wire        OEP_n,
    input  wire        OEL_n,
    output wire [15:0] P,
    output wire        P_oe
);
    am29516_core u (.CLKX(CLK), .ENX(!ENX_n), .CLKY(CLK), .ENY(!ENY_n), .CLKM(CLK), .ENM(!ENP_n),
                    .CLKL(CLK), .ENL(!ENP_n), .X(X), .XM(XM), .Y_in(Y_in), .YM(YM), .RND(RND),
                    .FA(FA), .FT(FT), .MSPSEL(MSPSEL), .OEP_n(OEP_n), .OEL_n(OEL_n), .P(P),
                    .P_oe(P_oe), .Y_out(Y_out), .Y_oe(Y_oe));
endmodule
