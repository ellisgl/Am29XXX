`default_nettype none
// Am29C101 16-bit CMOS microprocessor slice (AMD, April 1987;
// docs/Am29C101_datasheet_Apr87.pdf): a 16-bit Am2901C.
//
// Pins that are three-state, bidirectional or open-drain on the original are
// split into plain ports:
//   Y[15:0]       always the selected output; drive the pins only while
//                 Y_OE (= !OE_n) is HIGH.
//   F_ZERO        HIGH when F = 0. The original is open drain, so slices can
//                 be wired together: AND the F_ZERO of all slices.
//   RAM0, RAM15,  shift pins. *_oe HIGH means the slice drives *_out
//   Q0, Q15       (Table 3); otherwise the pin is an input read from *_in.
//                 Wire a slice's RAM15/Q15 to the next slice's RAM0/Q0.
//
// The submodules are the blocks of the datasheet block diagram.
//
// Timing: the Q register and the RAM load on the rising edge of CP. RAM
// reads are combinational (see am29101_ram.v).
//
// Cascading: ripple carry (CN16 -> next CN), or lookahead with P_n/G_n into
// an Am2902 (../Am2902).
module am29101 (
    input  wire        CP,
    input  wire [8:0]  I,
    input  wire [3:0]  A,
    input  wire [3:0]  B,
    input  wire [15:0] D,
    input  wire        CN,
    input  wire        OE_n,
    output wire [15:0] Y,
    output wire        Y_OE,
    output wire        F15,
    output wire        F_ZERO,
    output wire        CN16,
    output wire        OVR,
    output wire        P_n,
    output wire        G_n,
    input  wire        RAM0_in,
    output wire        RAM0_out,
    output wire        RAM0_oe,
    input  wire        RAM15_in,
    output wire        RAM15_out,
    output wire        RAM15_oe,
    input  wire        Q0_in,
    output wire        Q0_out,
    output wire        Q0_oe,
    input  wire        Q15_in,
    output wire        Q15_out,
    output wire        Q15_oe
);
    wire [2:0]  src  = I[2:0];
    wire [2:0]  fn   = I[5:3];
    wire [2:0]  dest = I[8:6];

    wire        ram_we, shift_dn, shift_up, q_load_f, q_shift, y_sel_a;
    wire [15:0] a_q, b_q, r, s, f, ram_d, q, q_next;

    am29101_decode u_dec (.DEST(dest), .RAM_WE(ram_we), .SHIFT_DN(shift_dn),
                       .SHIFT_UP(shift_up), .Q_LOAD_F(q_load_f), .Q_SHIFT(q_shift),
                       .Y_SEL_A(y_sel_a));

    am29101_ram u_ram (.CP(CP), .WE(ram_we), .A(A), .B(B), .DIN(ram_d), .AOUT(a_q), .BOUT(b_q));

    am29101_ram_shift u_ram_shift (.F(f), .SHIFT_DN(shift_dn), .SHIFT_UP(shift_up),
                       .RAM0_in(RAM0_in), .RAM15_in(RAM15_in), .DOUT(ram_d),
                       .RAM0_out(RAM0_out), .RAM0_oe(RAM0_oe),
                       .RAM15_out(RAM15_out), .RAM15_oe(RAM15_oe));

    am29101_q_shift u_q_shift (.F(f), .Q(q), .Q_LOAD_F(q_load_f), .Q_SHIFT(q_shift),
                       .SHIFT_DN(shift_dn), .SHIFT_UP(shift_up),
                       .Q0_in(Q0_in), .Q15_in(Q15_in), .QNEXT(q_next),
                       .Q0_out(Q0_out), .Q0_oe(Q0_oe), .Q15_out(Q15_out), .Q15_oe(Q15_oe));

    am29101_q_register u_q (.CP(CP), .D(q_next), .Q(q));

    am29101_source_sel u_src (.SRC(src), .A(a_q), .B(b_q), .D(D), .Q(q), .R(r), .S(s));

    am29101_alu u_alu (.FN(fn), .R(r), .S(s), .CN(CN), .F(f),
                       .CN16(CN16), .OVR(OVR), .P_n(P_n), .G_n(G_n));

    am29101_out_sel u_out (.A(a_q), .F(f), .Y_SEL_A(y_sel_a), .OE_n(OE_n), .Y(Y), .Y_OE(Y_OE),
                       .F15(F15), .F_ZERO(F_ZERO));
endmodule
