`default_nettype none
// Am29516 16 x 16-bit parallel multiplier (1985 data book), with a clock per
// register: CLKX (X, XM, RND), CLKY (Y, YM, RND), CLKM (MSP), CLKL (LSP).
// Active-LOW pins end in _n. The Y port (multiplier in, LSP out) is split
// into Y_in / Y_out / Y_oe; P is the product port and P_oe its enable.
module am29516 (
    input  wire        CLKX,
    input  wire        CLKY,
    input  wire        CLKM,
    input  wire        CLKL,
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
    am29516_core u (.CLKX(CLKX), .ENX(1'b1), .CLKY(CLKY), .ENY(1'b1), .CLKM(CLKM), .ENM(1'b1),
                    .CLKL(CLKL), .ENL(1'b1), .X(X), .XM(XM), .Y_in(Y_in), .YM(YM), .RND(RND),
                    .FA(FA), .FT(FT), .MSPSEL(MSPSEL), .OEP_n(OEP_n), .OEL_n(OEL_n), .P(P),
                    .P_oe(P_oe), .Y_out(Y_out), .Y_oe(Y_oe));
endmodule
