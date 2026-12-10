`default_nettype none
// Am29203 ALU: operand conditioning, carry look-ahead and logic functions.
//
// The Am29203 adds digit functions to the Am2903 ALU: the Note 4 and Note 5
// corrections (BCD <-> binary conversion, BCD divide by two), BCD add with
// the decimal G and P of Table 5 Notes 8 and 9, and BCD subtract (binary
// R + ~S + Cn, less 6 on a borrow). Their Gi/Pi, and so Cn+4 except for BCD
// add, come from the conditioned operands as for the other functions.
//
// Arithmetic (Table 2 functions 1-7 and the special functions of Table 4) is
// done as A' + B' + Cn on conditioned operands. The per-bit generate and
// propagate are then A'&B' and A'|B', which is what Table 5 lists for every
// arithmetic row. Logic functions (Table 2, 8-F, and 0 with I0 HIGH) compute
// F directly, and their Gi/Pi are copied from Table 5. Those values have no
// arithmetic meaning, but they still appear on the G and P pins.
module am29203_alu (
    input  wire [3:0] FN,     // I4..I1
    input  wire       SPECIAL,
    input  wire [3:0] SF,     // I8..I5, the special-function code
    input  wire       Z,      // Z pin as read back (wired-AND bus)
    input  wire       LSS,    // this slice is the least significant one
    input  wire [3:0] R,
    input  wire [3:0] S,
    input  wire       CN,
    output wire [3:0] F,
    output wire       G,      // group generate,  G3 + P3G2 + P3P2G1 + P3P2P1G0
    output wire       P,      // group propagate, P3P2P1P0
    output wire       C3,     // carry into bit 3
    output wire       C4,     // G + P.Cn
    output wire       LOGIC,  // a logic function: Cn+4 and OVR are forced LOW
    output wire       DG,     // BCD add: decimal generate (Note 9)
    output wire       DP      // BCD add: decimal propagate (Note 8)
);

    reg  [3:0] ra, sa;        // conditioned adder operands
    reg  [3:0] gl, pl;        // Gi/Pi for logic functions (Table 5)
    reg  [3:0] fl;            // F of a logic function
    reg        logic_op;
    wire [3:0] gi, pi;
    wire [2:0] c;

    assign gi = logic_op ? gl : (ra & sa);
    assign pi = logic_op ? pl : (ra | sa);

    // c[i] is the carry out of bit i, from the look-ahead equations.
    assign c[0] = gi[0] | (pi[0] & CN);
    assign c[1] = gi[1] | (pi[1] & gi[0]) | (pi[1] & pi[0] & CN);
    assign c[2] = gi[2] | (pi[2] & gi[1]) | (pi[2] & pi[1] & gi[0]) | (pi[2] & pi[1] & pi[0] & CN);

    always @* begin
        ra = 4'h0;
        sa = S;
        gl = 4'h0;
        pl = 4'hF;
        logic_op = 1'b0;
        fl = 4'h0;
        if (SPECIAL) begin
            case (SF)
                4'h0, 4'h2: ra = Z ? R : 4'h0;         // multiply: S + Cn or R + S + Cn
                4'h6:       ra = Z ? ~R : 4'h0;        // last multiply step: S - R - 1 + Cn
                4'h4:       ra = {3'b000, LSS};        // S + 1 + Cn at the LSS only
                4'h3:       ra = {3'b111, !LSS};       // S - 2 + Cn: 1110 at the LSS, 1111 above
                4'hB:       ra = R;                    // BCD R + S + Cn
                4'hD:       begin ra = R; sa = ~S; end // BCD R - S - 1 + Cn
                4'hF:       ra = ~R;                   // BCD S - R - 1 + Cn
                4'h5:       sa = Z ? ~S : S;           // sign/magnitude <-> two's complement
                4'hC, 4'hE: ra = Z ? ~R : R;           // divide: S + R + Cn or S - R - 1 + Cn
                default:    ra = 4'h0;                 // 1, 7, 8, 9, A: S + Cn (Gi/Pi)
            endcase
        end else begin
            case (FN)
                4'h0: begin logic_op = 1'b1; fl = 4'hF; end
                4'h1: ra = ~R;                         // S - R - 1 + Cn
                4'h2: begin ra = R; sa = ~S; end       // R - S - 1 + Cn
                4'h3: ra = R;                          // R + S + Cn
                4'h4: ra = 4'h0;                       // S + Cn
                4'h5: sa = ~S;                         // ~S + Cn
                4'h6: begin ra = R; sa = 4'h0; end     // R + Cn
                4'h7: begin ra = ~R; sa = 4'h0; end    // ~R + Cn
                4'h8: begin logic_op = 1'b1; fl = 4'h0; end
                4'h9: begin logic_op = 1'b1; fl = ~R & S;    gl = ~R & S; end
                4'hA: begin logic_op = 1'b1; fl = ~(R ^ S);  gl = R & S;  pl = R | S; end
                4'hB: begin logic_op = 1'b1; fl = R ^ S;     gl = ~R & S; pl = R | S; end
                4'hC: begin logic_op = 1'b1; fl = R & S;     gl = R & S;  end
                4'hD: begin logic_op = 1'b1; fl = ~(R | S);  gl = ~R & ~S; end
                4'hE: begin logic_op = 1'b1; fl = ~(R & S);  gl = R & S;  end
                default: begin logic_op = 1'b1; fl = R | S;  gl = ~R & ~S; end
            endcase
        end
    end

    wire [3:0] fsum = ra ^ sa ^ {c, CN};
    wire       g4   = gi[3] | (pi[3] & gi[2]) | (pi[3] & pi[2] & gi[1]) | (pi[3] & pi[2] & pi[1] & gi[0]);
    wire       p4   = &pi;
    wire       bin_c4 = g4 | (p4 & CN);

    // Table 5 Notes 8 and 9 (BCD add). Note 9 prints the factor (G0' + G1');
    // read as (G0' + G2'), the only form that gives decimal carries (see the
    // notes).
    assign DP = (pi[0] & pi[3]) | (pi[0] & gi[2]) | (pi[0] & gi[1] & pi[2]);
    assign DG = gi[3] | (gi[0] & gi[1] & pi[2]) | (gi[0] & gi[2]) | (pi[1] & gi[2]) |
                (pi[3] & (pi[1] | pi[2] | gi[0]));
    wire dec_c4 = DG | (DP & CN);

    // Note 4: S, or S - 3 if 8 or more. Note 5: S, or S + 3 if 5 or more.
    wire [3:0] to_bin = S[3] ? S - 4'd3 : S;
    wire [3:0] to_bcd = (S > 4'd4) ? S + 4'd3 : S;

    reg [3:0] fo;
    reg       c4o;
    always @* begin
        fo  = fsum;
        c4o = bin_c4;
        if (SPECIAL) begin
            case (SF)
                4'h1, 4'h7: fo = to_bin;
                4'h9:       fo = to_bcd;
                4'hB:       begin fo = dec_c4 ? fsum + 4'd6 : fsum; c4o = dec_c4; end
                4'hD, 4'hF: fo = bin_c4 ? fsum : fsum - 4'd6;
                default:    ;
            endcase
        end
    end

    assign F  = logic_op ? fl : fo;
    assign G  = g4;
    assign P  = p4;
    assign C3 = c[2];
    assign C4 = c4o;
    assign LOGIC = logic_op;
endmodule
