`default_nettype none
// Condition-code generator and multiplexer: drives the CT output.
//
// The 4-bit condition select comes from I[4:1] during a TEST instruction
// (USE_I = 1, which the decoder asserts only when IEN_n is LOW), otherwise
// from the T1-T4 pins. CT HIGH means the condition passed.
//
//   SEL   condition        SEL   condition
//   0000  (N ^ OVR) | Z    0110  Z | ~C
//   0001  N ^ OVR          0111  N
//   0010  Z                1000  LINK
//   0011  OVR              1001  Flag1
//   0100  LOW (0)          1010  Flag2
//   0101  C                1011  Flag3
//   11xx  not defined by the datasheet; drives 0
module am29116_test_logic (
    input  wire [7:0] STATUS,
    input  wire       USE_I,
    input  wire [3:0] I_SEL,     // I[4:1]
    input  wire [3:0] T_SEL,     // {T4, T3, T2, T1}
    output reg        CT
);
`include "am29116_defs.vh"

    wire [3:0] sel = USE_I ? I_SEL : T_SEL;

    wire z    = STATUS[ST_Z];
    wire c    = STATUS[ST_C];
    wire n    = STATUS[ST_N];
    wire ovr  = STATUS[ST_OVR];

    always @* begin
        case (sel)
            4'b0000: CT = (n ^ ovr) | z;
            4'b0001: CT = n ^ ovr;
            4'b0010: CT = z;
            4'b0011: CT = ovr;
            4'b0100: CT = 1'b0;
            4'b0101: CT = c;
            4'b0110: CT = z | ~c;
            4'b0111: CT = n;
            4'b1000: CT = STATUS[ST_LINK];
            4'b1001: CT = STATUS[ST_F1];
            4'b1010: CT = STATUS[ST_F2];
            4'b1011: CT = STATUS[ST_F3];
            default: CT = 1'b0;
        endcase
    end
endmodule
