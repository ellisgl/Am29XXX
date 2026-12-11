`default_nettype none
// Am29540 core: everything behind the two latches, which the top (latches)
// and am29540_clk (enabled registers) put in front of it.
module am29540_core (
    input  wire        CP,
    input  wire [3:0]  TLQ,
    input  wire [2:0]  TYQ,         // {RADIX4, PSD_n, DIT}
    input  wire [1:0]  I,
    input  wire [3:0]  AS,
    input  wire        OE_n,
    input  wire [15:0] A_in,
    output wire [15:0] A_out,
    output wire        A_oe,
    output wire        ODD,
    output wire        ITCOMP,
    output wire        FFTCOMP
);
    wire        radix4 = TYQ[2], psd_n = TYQ[1], dit = TYQ[0];
    wire [4:0]  lg, ks;
    wire [3:0]  s_m1, p;
    wire [15:0] nb_m1, b, offc, offr, data, coef, rvi, a0, g, j;
    wire        col_odd, knz;

    am29540_geometry u_geo (.TL(TLQ), .RADIX4(radix4), .LG(lg), .S_M1(s_m1), .NB_M1(nb_m1));
    am29540_butterfly_counter u_cnt (.CP(CP), .I(I), .S_M1(s_m1), .NB_M1(nb_m1), .P(p), .B(b),
                                     .ITCOMP(ITCOMP), .FFTCOMP(FFTCOMP), .ODD(col_odd));
    am29540_offset_register u_off (.CP(CP), .I(I), .AS_HI(AS[3:2]),
                                   .PORT(A_oe ? A_out : A_in), .OFFC(offc), .OFFR(offr));
    am29540_data_address u_data (.AS(AS[2:0]), .RADIX4(radix4), .PSD_n(psd_n), .LG(lg), .P(p),
                                 .B(b), .OFFC(offc), .ADDR(data), .A0(a0), .G(g), .J(j), .KS(ks));
    am29540_coefficient_address u_coef (.AS(AS[1:0]), .RADIX4(radix4), .PSD_n(psd_n), .DIT(dit),
                                        .LG(lg), .S_M1(s_m1), .P(p), .G(g), .J(j), .KS(ks),
                                        .A0(a0), .ADDR(coef));
    am29540_rvi_address u_rvi (.AS(AS[1:0]), .TL(TLQ), .P(p), .B(b), .OFFR(offr), .ADDR(rvi),
                               .KNZ(knz));
    am29540_output_mux u_out (.AS_HI(AS[3:2]), .OE_n(OE_n), .DATA(data), .COEF(coef), .RVI(rvi),
                              .ODD(col_odd), .KNZ(knz), .A_out(A_out), .A_oe(A_oe), .ODD_KNZ(ODD));
endmodule
