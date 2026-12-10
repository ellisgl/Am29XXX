`default_nettype none
// Am2901 four-bit bipolar microprocessor slice.
//
// Pins that are three-state, bidirectional or open-collector on the original
// are split into plain ports, because those belong at the FPGA pad level:
//   Y[3:0]       always the selected output; drive the pins only while Y_OE
//                (= !OE_n) is HIGH.
//   F_ZERO       HIGH when F = 0. The original pin is open-collector so that
//                slices can be wire-ANDed: AND the F_ZERO of all slices.
//   RAM0, RAM3,  shift pins. *_oe HIGH means the slice drives *_out (Figure 5);
//   Q0, Q3       otherwise the pin is an input read from *_in. Wire a slice's
//                RAM3/Q3 to the next more significant slice's RAM0/Q0.
//
// The submodules are the blocks of the datasheet block diagram.
//
// Timing: the Q register and the RAM load on the rising edge of CP. RAM
// reads are combinational. See rtl/am2901_ram.v.
//
// Cascading: ripple carry by wiring CN4 to the next slice's CN, or lookahead
// with P_n/G_n into an Am2902.
module am2901 (
    input  wire       CP,
    input  wire [8:0] I,
    input  wire [3:0] A,
    input  wire [3:0] B,
    input  wire [3:0] D,
    input  wire       CN,
    input  wire       OE_n,
    output wire [3:0] Y,
    output wire       Y_OE,
    output wire       F3,
    output wire       F_ZERO,
    output wire       CN4,
    output wire       OVR,
    output wire       P_n,
    output wire       G_n,
    input  wire       RAM0_in,
    output wire       RAM0_out,
    output wire       RAM0_oe,
    input  wire       RAM3_in,
    output wire       RAM3_out,
    output wire       RAM3_oe,
    input  wire       Q0_in,
    output wire       Q0_out,
    output wire       Q0_oe,
    input  wire       Q3_in,
    output wire       Q3_out,
    output wire       Q3_oe
);
    wire [2:0]  src  = I[2:0];
    wire [2:0]  fn   = I[5:3];
    wire [2:0]  dest = I[8:6];

    wire        ram_we, shift_dn, shift_up, q_load_f, q_shift, y_sel_a;
    wire [3:0] a_q, b_q, r, s, f, ram_d, q, q_next;

    am2901_decode u_dec (.DEST(dest), .RAM_WE(ram_we), .SHIFT_DN(shift_dn),
                       .SHIFT_UP(shift_up), .Q_LOAD_F(q_load_f), .Q_SHIFT(q_shift),
                       .Y_SEL_A(y_sel_a));

    am2901_ram u_ram (.CP(CP), .WE(ram_we), .A(A), .B(B), .DIN(ram_d), .AOUT(a_q), .BOUT(b_q));

    am2901_ram_shift u_ram_shift (.F(f), .SHIFT_DN(shift_dn), .SHIFT_UP(shift_up),
                       .RAM0_in(RAM0_in), .RAM3_in(RAM3_in), .DOUT(ram_d),
                       .RAM0_out(RAM0_out), .RAM0_oe(RAM0_oe),
                       .RAM3_out(RAM3_out), .RAM3_oe(RAM3_oe));

    am2901_q_shift u_q_shift (.F(f), .Q(q), .Q_LOAD_F(q_load_f), .Q_SHIFT(q_shift),
                       .SHIFT_DN(shift_dn), .SHIFT_UP(shift_up),
                       .Q0_in(Q0_in), .Q3_in(Q3_in), .QNEXT(q_next),
                       .Q0_out(Q0_out), .Q0_oe(Q0_oe), .Q3_out(Q3_out), .Q3_oe(Q3_oe));

    am2901_q_register u_q (.CP(CP), .D(q_next), .Q(q));

    am2901_source_sel u_src (.SRC(src), .A(a_q), .B(b_q), .D(D), .Q(q), .R(r), .S(s));

    am2901_alu u_alu (.FN(fn), .R(r), .S(s), .CN(CN), .F(f),
                       .CN4(CN4), .OVR(OVR), .P_n(P_n), .G_n(G_n));

    am2901_out_sel u_out (.A(a_q), .F(f), .Y_SEL_A(y_sel_a), .OE_n(OE_n), .Y(Y), .Y_OE(Y_OE),
                       .F3(F3), .F_ZERO(F_ZERO));
endmodule
