`default_nettype none
// Am29C101 16-bit ALU: Table 2 functions and the Table 7 flag equations.
//
// The arithmetic functions add the operands after the complement Table 7
// calls "substitute R-bar (S-bar) for Ri (Si)". G is the carry out of that
// sum with no carry in; P is the AND of every Pi = Ri + Si. In the five
// logic functions G and P are held HIGH (inactive) and Cn+16 and OVR LOW
// (Table 7; switching-characteristics note 5). That differs from the
// Am2901, whose flags in logic mode are odd functions of the operands.
// P_n and G_n are pin levels (active LOW).
module am29101_alu (
    input  wire [2:0]  FN,      // I5..I3
    input  wire [15:0] R,
    input  wire [15:0] S,
    input  wire        CN,
    output reg  [15:0] F,
    output reg         CN16,
    output reg         OVR,
    output reg         P_n,
    output reg         G_n
);
    localparam ADD = 3'd0, SUBR = 3'd1, SUBS = 3'd2, OR_ = 3'd3,
               AND_ = 3'd4, NOTRS = 3'd5, EXOR = 3'd6, EXNOR = 3'd7;

    wire [15:0] rc = (FN == SUBR) ? ~R : R;
    wire [15:0] sc = (FN == SUBS) ? ~S : S;
    wire [16:0] sum  = {1'b0, rc} + {1'b0, sc} + {16'b0, CN};
    /* verilator lint_off UNUSEDSIGNAL */
    wire [16:0] gsum = {1'b0, rc} + {1'b0, sc};     // only the carry out is used
    /* verilator lint_on UNUSEDSIGNAL */
    wire        c15  = sum[15] ^ rc[15] ^ sc[15];

    always @* begin
        {CN16, OVR, P_n, G_n} = 4'b0011;
        case (FN)
            ADD, SUBR, SUBS: begin
                F    = sum[15:0];
                CN16 = sum[16];
                OVR  = sum[16] ^ c15;
                P_n  = ~&(rc | sc);
                G_n  = ~gsum[16];
            end
            OR_:     F = R | S;
            AND_:    F = R & S;
            NOTRS:   F = ~R & S;
            EXOR:    F = R ^ S;
            EXNOR:   F = ~(R ^ S);
            default: F = 16'h0;         // unreachable
        endcase
    end
endmodule
