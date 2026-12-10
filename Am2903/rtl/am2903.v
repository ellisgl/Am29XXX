`default_nettype none
// Am2903 four-bit superslice (AMD 1985 Bipolar Microprocessor Logic and
// Interface databook, Am2903A, pp. 5-26..5-48; docs/Am2903A_1985-databook.pdf).
//
// Every bidirectional pin is split into _in, _out and _oe (_oe HIGH = the
// chip drives the pin). Where the original reads its own pin back (the Y
// port for the RAM write and zero detect, the DB port for the S operand) this
// module does the same: it uses _out while it drives and _in otherwise.
//
// Z is open collector. Z_out LOW means the slice pulls the line LOW; HIGH
// means it lets go. Z_in is the line as seen on the board (the wired-AND of
// every slice's Z_out and any external driver) and is the value the special
// functions read.
//
// The submodules are the blocks of the datasheet block diagram: RAM (with
// its output latches), R and S muxes, ALU, ALU shifter, Q shifter, Q register,
// zero detect and the instruction PLA, plus the flag outputs and the sign
// compare flip-flop of the special functions (Figure B).
//
// Timing differs from the original in one way, as in the Am2901 replica: the
// RAM, Q register and sign compare flip-flop all change on the rising edge
// of CP (docs/datasheet-notes.md).
module am2903 (
    input  wire       CP,
    input  wire [8:0] I,
    input  wire       IEN_n,
    input  wire [3:0] A,
    input  wire [3:0] B,
    input  wire       WE_n,
    input  wire       EA,
    input  wire [3:0] DA,
    input  wire       OEB_n,
    input  wire [3:0] DB_in,
    output wire [3:0] DB_out,
    output wire       DB_oe,
    input  wire       CN,
    input  wire       OEY_n,
    input  wire [3:0] Y_in,
    output wire [3:0] Y_out,
    output wire       Y_oe,
    output wire       CN4,
    output wire       G_n_N,      // G-bar, or N at the most significant slice
    output wire       P_n_OVR,    // P-bar, or OVR at the most significant slice
    input  wire       Z_in,
    output wire       Z_out,
    input  wire       LSS_n,      // tie LOW at the least significant slice
    input  wire       WRITE_MSS_in,  // WRITE/MSS pin: LOW = MSS, HIGH = IS (if LSS_n HIGH)
    output wire       WRITE_MSS_out, // WRITE, driven only at the LSS
    output wire       WRITE_MSS_oe,
    input  wire       SIO0_in,
    output wire       SIO0_out,
    output wire       SIO0_oe,
    input  wire       SIO3_in,
    output wire       SIO3_out,
    output wire       SIO3_oe,
    input  wire       QIO0_in,
    output wire       QIO0_out,
    output wire       QIO0_oe,
    input  wire       QIO3_in,
    output wire       QIO3_out,
    output wire       QIO3_oe
);
    wire [3:0] dst, ram_a, ram_b, r, s, f, q, q_next, y_bus;
    wire [1:0] qop;
    wire       special, sp_ok, lss, mss, sc;
    wire       grp_g, grp_p, c3, c4, logic_op;

    am2903_pla u_pla (.I(I), .IEN_n(IEN_n), .LSS_n(LSS_n), .WRITE_MSS_in(WRITE_MSS_in),
                      .DST(dst), .SPECIAL(special), .SP_OK(sp_ok), .LSS(lss), .MSS(mss),
                      .QOP(qop), .WRITE_MSS_out(WRITE_MSS_out), .WRITE_MSS_oe(WRITE_MSS_oe));

    // The RAM writes what is on the Y pins: the chip's own output while it
    // drives them, otherwise the external value.
    assign Y_oe  = !OEY_n;
    assign Y_out = y_bus;
    wire [3:0] y_pin = Y_oe ? y_bus : Y_in;

    am2903_ram u_ram (.CP(CP), .WE(!WE_n), .A(A), .B(B), .DIN(y_pin),
                      .AOUT(ram_a), .BOUT(ram_b));

    am2903_r_mux u_rmux (.EA(EA), .RAM_A(ram_a), .DA(DA), .R(r));

    am2903_s_mux u_smux (.I0(I[0]), .OEB_n(OEB_n), .RAM_B(ram_b), .DB_in(DB_in), .Q(q),
                         .DB_out(DB_out), .DB_oe(DB_oe), .S(s));

    am2903_alu u_alu (
        .FN(I[4:1]), .I0(I[0]), .SF(dst), .Z(Z_in), .LSS(lss),
        .R(r), .S(s), .CN(CN),
        .F(f), .G(grp_g), .P(grp_p), .C3(c3), .C4(c4), .LOGIC(logic_op)
    );

    am2903_flags u_flags (.DST(dst), .SP_OK(sp_ok), .MSS(mss), .LOGIC(logic_op), .C3(c3),
                          .C4(c4), .GRP_G(grp_g), .GRP_P(grp_p), .Z(Z_in), .F(f[3:1]), .S3(s[3]),
                          .Q(q[3:1]), .CN4(CN4), .G_n_N(G_n_N), .P_n_OVR(P_n_OVR));

    am2903_alu_shifter u_ash (.DST(dst), .SPECIAL(special), .MSS(mss), .F(f), .R3(r[3]), .S3(s[3]),
                              .C3(c3), .C4(c4), .SIO0_in(SIO0_in), .SIO3_in(SIO3_in),
                              .Y(y_bus), .SIO0_out(SIO0_out), .SIO0_oe(SIO0_oe),
                              .SIO3_out(SIO3_out), .SIO3_oe(SIO3_oe));

    am2903_q_shifter u_qsh (.QOP(qop), .F(f), .Q(q), .QIO0_in(QIO0_in), .QIO3_in(QIO3_in),
                            .QNEXT(q_next), .QIO0_out(QIO0_out), .QIO0_oe(QIO0_oe),
                            .QIO3_out(QIO3_out), .QIO3_oe(QIO3_oe));

    am2903_q_register u_q (.CP(CP), .EN(!IEN_n), .D(q_next), .Q(q));

    am2903_sign_compare u_sc (.CP(CP), .EN(!IEN_n && sp_ok && (dst == 4'hA || dst == 4'hC)),
                              .D(r[3] ^ f[3]), .Q(sc));

    am2903_zero u_zero (.DST(dst), .SP_OK(sp_ok), .LSS(lss), .MSS(mss), .Y_PIN(y_pin),
                        .Q(q), .F(f), .S3(s[3]), .SC(sc), .Z_out(Z_out));
endmodule
