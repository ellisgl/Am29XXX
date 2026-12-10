`default_nettype none
// Floating-point ALU (data book Figure 1): operation stage, rounding stage,
// exception stage with the status flag generator.
module am29325_alu (
    input  wire [2:0]  OP,
    input  wire        IEEE,
    input  wire [1:0]  RND,
    input  wire        PROJ,
    input  wire [31:0] R,
    input  wire [31:0] S,
    output wire [31:0] F,
    output wire [5:0]  FLAGS
);
    wire dec = !IEEE;
    // IEEE-TO-DEC reads R as IEEE, DEC-TO-IEEE as DEC, whatever the mode
    wire r_dec = (OP == 3'd6) ? 1'b0 : (OP == 3'd7) ? 1'b1 : dec;

    wire        as_, az, ai, an, asn, ar, bs, bz, bi, bn, bsn, br;
    wire [11:0] ax, bx;
    wire [23:0] am, bm;
    am29325_unpack u_ur (.W(R), .DEC(r_dec), .SIGN(as_), .X(ax), .M(am), .ZERO(az), .INF(ai),
                         .NAN(an), .SNAN(asn), .RESV(ar));
    am29325_unpack u_us (.W(S), .DEC(dec), .SIGN(bs), .X(bx), .M(bm), .ZERO(bz), .INF(bi),
                         .NAN(bn), .SNAN(bsn), .RESV(br));

    wire        spec, sign, sticky, idest;
    wire [31:0] sw;
    wire [5:0]  sf;
    wire [11:0] x;
    wire [63:0] man;
    am29325_operation u_op (.OP(OP), .DEC(dec), .RND(RND), .PROJ(PROJ), .R(R), .S(S),
                            .AS(as_), .AX(ax), .AM(am), .AZ(az), .AI(ai), .AN(an), .ASN(asn), .AR(ar),
                            .BS(bs), .BX(bx), .BM(bm), .BZ(bz), .BI(bi), .BN(bn), .BSN(bsn), .BR(br),
                            .SPEC(spec), .SW(sw), .SF(sf), .SIGN(sign), .X(x), .MAN(man),
                            .STICKY(sticky), .IDEST(idest));

    wire [11:0] xr;
    wire [22:0] mr;
    wire        inexact, int_ovf;
    wire [31:0] int_v;
    am29325_rounding u_rnd (.DEC(dec), .RND(RND), .SIGN(sign), .X(x), .MAN(man), .STICKY(sticky),
                            .IDEST(idest), .XR(xr), .MR(mr), .INEXACT(inexact), .INT(int_v),
                            .INT_OVF(int_ovf));

    am29325_exception u_exc (.DEC(dec), .SPEC(spec), .SW(sw), .SF(sf), .IDEST(idest), .SIGN(sign),
                             .XR(xr), .MR(mr), .INEXACT(inexact), .INT(int_v), .INT_OVF(int_ovf),
                             .F(F), .FLAGS(FLAGS));
endmodule
