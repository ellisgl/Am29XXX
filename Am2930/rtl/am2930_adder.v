`default_nettype none
// Am2930 full adder: Y = A + B + Cn, with carry generate/propagate for
// look-ahead. For instructions that do not add, Cn is inhibited
// (docs/datasheet-notes.md).
module am2930_adder (
    input  wire [3:0] A,
    input  wire [3:0] B,
    input  wire       CIN,
    output wire [3:0] SUM,
    output wire       CN4,
    output wire       G_n,
    output wire       P_n
);
    wire [3:0] gi = A & B;
    wire [3:0] pi = A | B;
    wire       grp_g = gi[3] | (pi[3] & gi[2]) | (pi[3] & pi[2] & gi[1]) | (pi[3] & pi[2] & pi[1] & gi[0]);
    wire [4:0] s5  = {1'b0, A} + {1'b0, B} + {4'b0000, CIN};
    assign SUM = s5[3:0];
    assign CN4 = s5[4];
    assign G_n = !grp_g;
    assign P_n = !(&pi);
endmodule
