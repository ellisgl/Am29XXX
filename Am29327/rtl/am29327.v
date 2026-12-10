// Am29C327 double-precision floating-point processor (AMD, 1988 data book,
// Advance Information). Figure 1: operand router, R and S registers, register
// file, mode register, P/Q/T input multiplexers, instruction register,
// floating-point and integer ALU, F register, status register, output
// multiplexer and master/slave comparator. Bidirectional pins are split into
// _out / _oe / _in; FL is {SIGN, FLAG6 .. FLAG1}.
module am29327 (
    input  wire        CLK,
    input  wire [31:0] R,
    input  wire [31:0] S,
    input  wire        SDR, SDS,         // S/DR, S/DS: HIGH single precision
    input  wire        ENR_n, ENS_n, ENF_n, ENRF_n, ENI_n,
    input  wire [3:0]  PSEL, QSEL, TSEL,
    input  wire [2:0]  RM,
    input  wire [13:0] I,
    input  wire        SDF,
    input  wire [2:0]  RFSEL,
    input  wire        FSEL,
    input  wire        OEF_n, OES_n,
    input  wire        SLAVE,            // LOW: slave
    output wire [31:0] F_out,
    output wire        F_oe,
    input  wire [31:0] F_in,
    output wire [6:0]  FL_out,
    output wire        FL_oe,
    input  wire [6:0]  FL_in,
    output wire        MSERR
);
    wire [20:0]  mode;
    wire [3:0]   ir_psel, ir_qsel, ir_tsel;
    wire [2:0]   ir_rm;
    wire [13:0]  ir_i;
    wire         ir_sdf;
    wire [63:0]  r_d, s_d, r_q, s_q, p, q, t, y, f;
    wire         r_dbl, s_dbl, p_dbl, q_dbl, t_dbl, y_sdf, tint;
    wire [3:0]   t_sel;
    wire [519:0] rf;
    wire [6:0]   yfl;

    am29327_operand_router u_operand_router (.CLK(CLK), .R(R), .S(S), .M14(mode[14]), .M15(mode[15]),
                                             .M16(mode[16]), .r_d(r_d), .s_d(s_d));
    am29327_operand_register u_r_register (.CLK(CLK), .EN_n(ENR_n), .d(r_d), .sd(SDR), .q(r_q), .dbl(r_dbl));
    am29327_operand_register u_s_register (.CLK(CLK), .EN_n(ENS_n), .d(s_d), .sd(SDS), .q(s_q), .dbl(s_dbl));
    am29327_instruction_register u_instruction_register (
        .CLK(CLK), .ENI_n(ENI_n), .PSEL_d(PSEL), .QSEL_d(QSEL), .TSEL_d(TSEL), .RM_d(RM), .I_d(I), .SDF_d(SDF),
        .PSEL(ir_psel), .QSEL(ir_qsel), .TSEL(ir_tsel), .RM(ir_rm), .I(ir_i), .SDF(ir_sdf));
    am29327_mode_register u_mode_register (.CLK(CLK), .load(ir_i[4:0] == 5'b11111), .R(R), .mode(mode));
    am29327_register_file u_register_file (.CLK(CLK), .ENRF_n(ENRF_n), .RFSEL(RFSEL), .d(y), .sd(y_sdf), .rf(rf));
    am29327_operand_mux u_p_mux (.sel(ir_psel), .isint(ir_i[5]), .fmt(mode[1:0]), .r(r_q), .rdbl(r_dbl),
                                 .s(s_q), .sdbl(s_dbl), .rf(rf), .w(p), .dbl(p_dbl));
    am29327_operand_mux u_q_mux (.sel(ir_qsel), .isint(ir_i[5]), .fmt(mode[1:0]), .r(r_q), .rdbl(r_dbl),
                                 .s(s_q), .sdbl(s_dbl), .rf(rf), .w(q), .dbl(q_dbl));
    am29327_operand_mux u_t_mux (.sel(t_sel), .isint(tint), .fmt(mode[1:0]), .r(r_q), .rdbl(r_dbl),
                                 .s(s_q), .sdbl(s_dbl), .rf(rf), .w(t), .dbl(t_dbl));
    am29327_alu u_alu (.CLK(CLK), .mode(mode), .I(ir_i), .RM(ir_rm), .SDF(ir_sdf), .TSEL(ir_tsel),
                       .P(p), .Q(q), .T(t), .pdbl(p_dbl), .qdbl(q_dbl), .tdbl(t_dbl),
                       .tsel_e(t_sel), .tint_e(tint), .Y(y), .Yfl(yfl), .Ysdf(y_sdf));
    am29327_f_register u_f_register (.CLK(CLK), .ENF_n(ENF_n), .M17(mode[17]), .d(y), .q(f));
    am29327_status_register u_status_register (.CLK(CLK), .M18(mode[18]), .d(yfl), .q(FL_out));
    am29327_output_mux u_output_mux (.FSEL(FSEL), .f(f), .y(F_out));
    am29327_ms_comparator u_ms_comparator (.SLAVE(SLAVE), .OEF_n(OEF_n), .OES_n(OES_n), .f(F_out), .fl(FL_out),
                                           .F_in(F_in), .FL_in(FL_in), .F_oe(F_oe), .FL_oe(FL_oe), .MSERR(MSERR));
endmodule
