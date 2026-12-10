`default_nettype none
// Operation stage (data book Figure 1): the infinitely precise result of the
// selected operation as sign, exponent X (weight of MAN[63]), a normalized
// 64-bit mantissa and a sticky bit; or, for NAN / reserved operands,
// infinities, invalid operations, exact zeros and the IEEE <-> DEC
// conversions, the final result itself (SPEC).
//   OP  0 R+S, 1 R-S, 2 R*S, 3 2-S, 4 INT-TO-FP, 5 FP-TO-INT,
//       6 IEEE-TO-DEC, 7 DEC-TO-IEEE
module am29325_operation (
    input  wire [2:0]  OP,
    input  wire        DEC,        // IEEE/DEC LOW
    input  wire [1:0]  RND,
    input  wire        PROJ,
    input  wire [31:0] R,
    input  wire [31:0] S,
    // R and S decoded (R in the format the operation reads)
    input  wire        AS, input wire [11:0] AX, input wire [23:0] AM,
    input  wire        AZ, AI, AN, ASN, AR,
    input  wire        BS, input wire [11:0] BX, input wire [23:0] BM,
    input  wire        BZ, BI, BN, BSN, BR,
    output reg         SPEC,
    output reg  [31:0] SW,
    output reg  [5:0]  SF,         // {INV, OVF, UNF, INE, ZER, NAN}
    output reg         SIGN,
    output reg  [11:0] X,
    output reg  [63:0] MAN,
    output reg         STICKY,
    output reg         IDEST       // integer destination (FP-TO-INT)
);
    localparam [31:0] QNAN = 32'h7FA00000, RESV = 32'h80000000;
    localparam [5:0]  F_INV = 6'b100001, F_NAN = 6'b000001, F_ZER = 6'b000010;

    // a NAN made quiet: bit 22 LOW, bit 21 HIGH, sign 0
    function automatic [31:0] quiet(input [30:23] e, input [20:0] f);
        quiet = {1'b0, e, 1'b0, 1'b1, f};
    endfunction

    function automatic [5:0] clz52(input [51:0] v);
        integer i;
        begin
            clz52 = 6'd52;
            for (i = 0; i < 52; i = i + 1)
                if (v[i]) clz52 = 6'd51 - i[5:0];
        end
    endfunction

    function automatic [4:0] clz32(input [31:0] v);
        integer i;
        begin
            clz32 = 5'd0;
            for (i = 0; i < 32; i = i + 1)
                if (v[i]) clz32 = 5'd31 - i[4:0];
        end
    endfunction

    // operand A: R, or the constant 2.0 for 2 MINUS S
    wire        two = OP == 3'd3;
    wire        sa  = two ? 1'b0 : AS;
    wire [11:0] xa  = two ? 12'd1 : AX;
    wire [23:0] ma  = two ? 24'h800000 : AM;
    wire        za  = !two && AZ, ia = !two && AI, na = !two && AN, sna = !two && ASN, ra = !two && AR;
    wire        sb  = BS ^ (OP == 3'd1 || two);     // effective sign of S

    // ---- addition ---------------------------------------------------------
    wire        a_ge  = BZ || ($signed(xa) > $signed(BX)) || (xa == BX && ma >= BM);
    wire        a_big = !za && a_ge;          // |A| >= |S|
    wire        s_big = a_big ? sa : sb, s_sml = a_big ? sb : sa;
    wire [11:0] x_big = a_big ? xa : BX, x_sml = a_big ? BX : xa;
    wire [23:0] m_big = a_big ? ma : (BZ ? 24'd0 : BM);
    wire [23:0] m_sml = a_big ? (BZ ? 24'd0 : BM) : (za ? 24'd0 : ma);
    wire [11:0] dd    = x_big - x_sml;
    wire [5:0]  d     = (za || BZ || dd > 12'd63) ? 6'd63 : dd[5:0];
    wire [114:0] al   = {m_sml, 91'd0} >> d;
    wire [50:0] b_al  = al[114:64];
    wire        b_st  = |al[63:0];
    wire        eff_sub = s_big ^ s_sml;
    wire [51:0] sum   = eff_sub ? ({1'b0, m_big, 27'd0} - {1'b0, b_al} - {51'd0, b_st})
                                : ({1'b0, m_big, 27'd0} + {1'b0, b_al});
    wire [5:0]  lz    = clz52(sum);
    wire [51:0] sum_n = sum << lz;

    // ---- multiplication -----------------------------------------------------
    wire [47:0] prod  = AM * BM;

    // ---- INT-TO-FP ------------------------------------------------------------
    wire [31:0] mag   = R[31] ? (32'd0 - R) : R;
    wire [4:0]  lzi   = clz32(mag);
    wire [31:0] mag_n = mag << lzi;

    always @* begin
        SPEC = 1'b0; SW = 32'd0; SF = 6'd0;
        SIGN = 1'b0; X = 12'd0; MAN = 64'd0; STICKY = 1'b0; IDEST = 1'b0;
        case (OP)
            3'd6: begin                                   // IEEE-TO-DEC
                SPEC = 1'b1;
                if (AN) begin SW = RESV; SF = F_INV; end
                else if (AI || (!AZ && $signed(AX) >= 12'sd127)) begin SW = RESV; SF = 6'b010101; end
                else if (AZ) begin SW = 32'd0; SF = F_ZER; end
                else begin SW = {AS, AX[7:0] + 8'd129, AM[22:0]}; SF = 6'd0; end
            end
            3'd7: begin                                   // DEC-TO-IEEE
                SPEC = 1'b1;
                if (AR) begin SW = QNAN; SF = F_INV; end
                else if (AZ) begin SW = 32'd0; SF = F_ZER; end
                else if ($signed(AX) < -12'sd126) begin SW = {AS, 31'd0}; SF = 6'b001110; end
                else begin SW = {AS, AX[7:0] + 8'd127, AM[22:0]}; SF = 6'd0; end
            end
            3'd4: begin                                   // INT-TO-FP
                if (R == 32'd0) begin SPEC = 1'b1; SW = 32'd0; SF = F_ZER; end
                else begin
                    SIGN = R[31]; X = 12'd31 - {7'd0, lzi}; MAN = {mag_n, 32'd0};
                end
            end
            3'd5: begin                                   // FP-TO-INT
                if (AR) begin SPEC = 1'b1; SW = R; SF = F_NAN; end
                else if (AN) begin SPEC = 1'b1; SW = quiet(R[30:23], R[20:0]); SF = F_INV; end
                else if (AI) begin SPEC = 1'b1; SW = QNAN; SF = F_INV; end
                else if (AZ) begin SPEC = 1'b1; SW = 32'd0; SF = F_ZER; end
                else begin SIGN = AS; X = AX; MAN = {AM, 40'd0}; IDEST = 1'b1; end
            end
            default: begin                                // R+S, R-S, R*S, 2-S
                if (ra) begin SPEC = 1'b1; SW = R; SF = F_NAN; end
                else if (BR) begin SPEC = 1'b1; SW = S; SF = F_NAN; end
                else if (na || BN) begin
                    SPEC = 1'b1; SW = na ? quiet(R[30:23], R[20:0]) : quiet(S[30:23], S[20:0]);
                    SF = ((na && sna) || (BN && BSN)) ? F_INV : F_NAN;
                end else if (OP == 3'd2) begin            // R*S
                    if (ia || BI) begin
                        SPEC = 1'b1;
                        if (za || BZ) begin SW = QNAN; SF = F_INV; end
                        else begin SW = {sa ^ BS, 31'h7F800000}; SF = 6'd0; end
                    end else if (za || BZ) begin
                        SPEC = 1'b1; SW = {(sa ^ BS) && !DEC, 31'd0}; SF = F_ZER;
                    end else begin
                        SIGN = sa ^ BS;
                        X = xa + BX + {11'd0, prod[47]};
                        MAN = prod[47] ? {prod, 16'd0} : {prod[46:0], 17'd0};
                    end
                end else begin                            // R+S, R-S, 2-S
                    if (ia || BI) begin
                        SPEC = 1'b1;
                        if (ia && BI && (sa != sb || PROJ)) begin SW = QNAN; SF = F_INV; end
                        else begin SW = {ia ? sa : sb, 31'h7F800000}; SF = 6'd0; end
                    end else if (sum == 52'd0 && !b_st) begin
                        SPEC = 1'b1; SF = F_ZER;
                        SW = {!DEC && ((sa == sb) ? sa : (RND == 2'd1)), 31'd0};
                    end else begin
                        SIGN = s_big;
                        X = x_big + 12'd1 - {6'd0, lz};
                        MAN = {sum_n, 12'd0};
                        STICKY = b_st;
                    end
                end
            end
        endcase
    end
endmodule
