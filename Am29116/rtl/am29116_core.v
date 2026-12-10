`default_nettype none
// Am29116 / Am29117 processor core: every block of the datasheet's
// Figure 1 except the data latch, which is where the two chips differ
// (Am29116: on the bidirectional Y bus; Am29117: on a separate D port).
// The top levels am29116.v and ../Am29117/rtl/am29117.v add the latch.
//
// Timing: everything happens on the rising edge of CP, which ends a cycle.
// RAM writes, ACC, status and the instruction latch all update then. RAM reads
// are combinational. See rtl/am29116_ram.v for how this maps onto the
// original part's latches.
module am29116_core (
    input  wire [15:0] I,
    input  wire        IEN_n,
    input  wire        SRE_n,
    input  wire        OEt,
    input  wire        CP,
    input  wire [3:0]  Tin,
    input  wire [15:0] DLATCH,    // data latch output
    output wire [3:0]  Tout,
    output wire [15:0] YBUS,      // internal Y bus (ALU output)
    output wire        CT
);
`include "am29116_defs.vh"

    // ------------------------------------------------------ instruction
    wire [15:0] instr;
    wire        phase2;

    wire        d_valid, d_imm, d_test, d_byte;
    wire [3:0]  d_src_r, d_src_s, d_src_u, d_alu_op;
    wire [2:0]  d_fn, d_fill;
    wire [1:0]  d_cin;
    wire        d_sh_up, d_wr_ram, d_wr_acc, d_wr_st, d_ld_flags, d_z_zero, d_ld_link;
    wire [7:0]  d_st_set, d_st_clr;

    am29116_instruction_latch u_il (
        .CP(CP), .IEN_n(IEN_n), .I(I), .IMM(d_imm), .INSTR(instr), .PHASE2(phase2));

    am29116_decoder u_dec (
        .I(instr), .VALID(d_valid), .IMM(d_imm), .TEST(d_test), .BYTE(d_byte),
        .SRC_R(d_src_r), .SRC_S(d_src_s), .SRC_U(d_src_u), .FN(d_fn),
        .ALU_OP(d_alu_op), .CIN(d_cin), .SH_UP(d_sh_up), .FILL(d_fill),
        .WR_RAM(d_wr_ram), .WR_ACC(d_wr_acc), .WR_ST(d_wr_st),
        .LD_FLAGS(d_ld_flags), .Z_ZERO(d_z_zero), .LD_LINK(d_ld_link),
        .ST_SET(d_st_set), .ST_CLR(d_st_clr));

    // Results are committed at the end of a cycle only if IEN_n is LOW, and
    // never at the end of the first cycle of an immediate instruction.
    wire commit = d_valid && !IEN_n && !(d_imm && !phase2);

    // ------------------------------------------------------ storage
    wire [15:0] ram_q, acc_q, y;
    wire [15:0] d_q = DLATCH;
    wire [7:0]  st;

    am29116_ram u_ram (.CP(CP), .WE(commit && d_wr_ram), .BYTE(d_byte),
               .ADDR(instr[4:0]), .Din(y), .Dout(ram_q));

    am29116_acc u_acc (.CP(CP), .WE(commit && d_wr_acc), .BYTE(d_byte), .D(y), .Q(acc_q));

    // ------------------------------------------------------ operands
    wire [3:0]  n    = instr[12:9];
    wire [15:0] p2n  = 16'h0001 << n;

    // Operand sources, indexed by the decoder's SRC_* codes. (A function that
    // read these as module-level signals would not be re-evaluated when they
    // change in simulation, only when its argument does.)
    wire [15:0] source [0:15];
    assign source[SRC_RAM]    = ram_q;
    assign source[SRC_ACC]    = acc_q;
    assign source[SRC_D]      = d_q;
    assign source[SRC_I]      = I;                      // immediate data
    assign source[SRC_ZERO]   = 16'h0000;
    assign source[SRC_D0E]    = {8'h00, d_q[7:0]};
    assign source[SRC_DSE]    = {{8{d_q[7]}}, d_q[7:0]};
    assign source[SRC_P2N]    = p2n;
    assign source[SRC_NP2N]   = ~p2n;
    assign source[SRC_STATUS] = {8'h00, st};
    assign source[SRC_ONES]   = 16'hFFFF;
    assign source[11] = 16'h0000;
    assign source[12] = 16'h0000;
    assign source[13] = 16'h0000;
    assign source[14] = 16'h0000;
    assign source[15] = 16'h0000;

    wire [15:0] r = source[d_src_r];
    wire [15:0] s = source[d_src_s];
    wire [15:0] u = source[d_src_u];

    // ------------------------------------------------------ function units
    wire [15:0] rot_u;
    wire [15:0] prio;

    am29116_barrel_shifter u_bs (.D(u), .N(n), .BYTE(d_byte), .Y(rot_u));
    am29116_priority_encoder u_pe (.R(r), .MASK(s), .BYTE(d_byte), .Y(prio));

    // Single-bit shift. Byte-mode upper bytes follow the datasheet's Y-bus
    // formulas (docs/datasheet-notes.md, decision 2); they are never stored.
    reg        fill;
    reg [15:0] shifted;
    reg        sh_link;
    always @* begin
        case (d_fill)
            FILL_1:    fill = 1'b1;
            FILL_LINK: fill = st[ST_LINK];
            FILL_QC:   fill = st[ST_C];
            FILL_NXV:  fill = st[ST_N] ^ st[ST_OVR];
            default:   fill = 1'b0;
        endcase
        if (!d_byte) begin
            shifted = d_sh_up ? {u[14:0], fill} : {fill, u[15:1]};
            sh_link = d_sh_up ? u[15] : u[0];
        end else if (d_sh_up) begin
            shifted = {u[6:0], u[7], u[6:0], fill};
            sh_link = u[7];
        end else begin
            shifted = {fill, u[7:1], fill, u[7:1]};
            sh_link = u[0];
        end
    end

    // CRC (word mode only). R = check sum (RAM), S = polynomial (ACC).
    wire        crcf_fb = st[ST_LINK] ^ r[15];
    wire        crcr_fb = st[ST_LINK] ^ r[0];
    wire [15:0] crcf    = {r[14:0], 1'b0} ^ (s & {16{crcf_fb}});
    wire [15:0] crcr    = {1'b0, r[15:1]} ^ (s & {16{crcr_fb}});

    reg [15:0] fn_out;
    reg        link_in;
    always @* begin
        link_in = sh_link;
        case (d_fn)
            FN_SHIFT: fn_out = shifted;
            FN_ROT:   fn_out = rot_u;
            FN_MERGE: fn_out = (r & ~s) | (rot_u & s);
            FN_COMP:  fn_out = (r ^ rot_u) & ~s;
            FN_PRIO:  fn_out = prio;
            FN_CRCF:  begin fn_out = crcf; link_in = r[15]; end
            FN_CRCR:  begin fn_out = crcr; link_in = r[0];  end
            default:  fn_out = r;
        endcase
    end

    // Everything except FN_ALU goes through the ALU as PASS, so its N and Z
    // come from the result and C = OVR = 0.
    wire        use_alu = (d_fn == FN_ALU);
    wire        cin     = (d_cin == CIN_1) ? 1'b1 :
                          (d_cin == CIN_QC) ? st[ST_C] : 1'b0;
    wire        f_c, f_n, f_ovr, f_z;

    am29116_alu u_alu (.OP(use_alu ? d_alu_op : ALU_PASS), .BYTE(d_byte), .CIN(cin),
               .R(use_alu ? r : fn_out), .S(s), .F(y),
               .C(f_c), .N(f_n), .OVR(f_ovr), .Z(f_z));

    // ------------------------------------------------------ status
    am29116_status_register u_st (
        .CP(CP), .EN(commit && !SRE_n), .BYTE(d_byte),
        .LD_FLAGS(d_ld_flags), .Z_IN(f_z && !d_z_zero), .C_IN(f_c), .N_IN(f_n), .OVR_IN(f_ovr),
        .LD_LINK(d_ld_link), .LINK_IN(link_in),
        .SET(d_st_set), .CLR(d_st_clr),
        .LD_Y(d_wr_st), .Y(y[7:0]), .Q(st));

    // ------------------------------------------------------ outputs
    assign YBUS = y;
    assign Tout = st[3:0];                 // T4..T1 = OVR, N, C, Z

    // The TEST instruction selects the condition while IEN_n is LOW;
    // otherwise T4..T1 do. With OEt HIGH the T pins carry the chip's own
    // status, which is what the mux then sees.
    am29116_test_logic u_tl (
        .STATUS(st), .USE_I(d_test && !IEN_n && !phase2), .I_SEL(instr[4:1]),
        .T_SEL(OEt ? st[3:0] : Tin), .CT(CT));
endmodule
