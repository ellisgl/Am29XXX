`default_nettype none
// Am29516 / Am29517 core: the blocks with a clock and an enable per register
// (the Am29516 and the Am29517 tops differ only in how they drive them).
module am29516_core (
    input  wire        CLKX, ENX,
    input  wire        CLKY, ENY,
    input  wire        CLKM, ENM,
    input  wire        CLKL, ENL,
    input  wire [15:0] X,
    input  wire        XM,
    input  wire [15:0] Y_in,
    input  wire        YM,
    input  wire        RND,
    input  wire        FA,
    input  wire        FT,
    input  wire        MSPSEL,
    input  wire        OEP_n,
    input  wire        OEL_n,
    output wire [15:0] P,
    output wire        P_oe,
    output wire [15:0] Y_out,
    output wire        Y_oe
);
    wire [15:0] xq, yq, msp, lsp, msp_q, lsp_q;
    wire        xmq, ymq, rndq;
    wire [15:0] y = Y_oe ? Y_out : Y_in;        // the Y port
    am29516_input_register u_x (.CLK(CLKX), .EN(ENX), .D(X), .M(XM), .Q(xq), .QM(xmq));
    am29516_input_register u_y (.CLK(CLKY), .EN(ENY), .D(y), .M(YM), .Q(yq), .QM(ymq));
    am29516_round_register u_rnd (.CLKX(CLKX), .ENX(ENX), .CLKY(CLKY), .ENY(ENY), .RND(RND),
                                  .Q(rndq));
    am29516_multiplier_array u_arr (.X(xq), .XM(xmq), .Y(yq), .YM(ymq), .RND(rndq), .FA(FA),
                                    .MSP(msp), .LSP(lsp));
    am29516_product_register u_msp (.CLK(CLKM), .EN(ENM), .FT(FT), .D(msp), .Q(msp_q));
    am29516_product_register u_lsp (.CLK(CLKL), .EN(ENL), .FT(FT), .D(lsp), .Q(lsp_q));
    am29516_output_mux u_out (.MSP(msp_q), .LSP(lsp_q), .MSPSEL(MSPSEL), .OEP_n(OEP_n),
                              .OEL_n(OEL_n), .P(P), .P_oe(P_oe), .Y_out(Y_out), .Y_oe(Y_oe));
endmodule
