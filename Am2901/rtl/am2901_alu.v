`default_nettype none
// Am2901 ALU: Figure 4 functions and the Figure 9 flag equations.
//
// Per-bit propagate and generate are Pi = Ri + Si, Gi = Ri.Si after the
// operand complement that Figure 9 calls "substitute R-bar (S-bar) for Ri (Si)".
// The flag outputs are pin levels: P_n and G_n are active LOW.
module am2901_alu (
    input  wire [2:0] FN,       // I5..I3
    input  wire [3:0] R,
    input  wire [3:0] S,
    input  wire       CN,
    output reg  [3:0] F,
    output reg        CN4,
    output reg        OVR,
    output reg        P_n,
    output reg        G_n
);
    localparam ADD = 3'd0, SUBR = 3'd1, SUBS = 3'd2, OR_ = 3'd3,
               AND_ = 3'd4, NOTRS = 3'd5, EXOR = 3'd6, EXNOR = 3'd7;

    wire inv_r = (FN == SUBR) || (FN == NOTRS) || (FN == EXOR);
    wire inv_s = (FN == SUBS);
    wire [3:0] rc = inv_r ? ~R : R;          // operands after the complement
    wire [3:0] sc = inv_s ? ~S : S;
    wire [3:0] p = rc | sc;
    wire [3:0] g = rc & sc;

    // Lookahead terms of Figure 9's definitions.
    wire all_p = &p;
    wire any_g = |g;
    wire gen   = g[3] | p[3]&g[2] | p[3]&p[2]&g[1] | p[3]&p[2]&p[1]&g[0];
    wire c4    = gen | all_p & CN;
    wire c3    = g[2] | p[2]&g[1] | p[2]&p[1]&g[0] | p[2]&p[1]&p[0]&CN;
    wire c2    = g[1] | p[1]&g[0] | p[1]&p[0]&CN;
    wire c1    = g[0] | p[0]&CN;

    // Row 7 note: the two bracketed terms, built from Pi-bar and Gi-bar.
    wire [3:0] np = ~p;
    wire [3:0] ng = ~g;
    wire x2 = np[2] | ng[2]&np[1] | ng[2]&ng[1]&np[0] | ng[2]&ng[1]&ng[0]&CN;
    wire x3 = np[3] | ng[3]&np[2] | ng[3]&ng[2]&np[1] | ng[3]&ng[2]&ng[1]&np[0]
            | ng[3]&ng[2]&ng[1]&ng[0]&CN;

    always @* begin
        case (FN)
            ADD, SUBR, SUBS: begin
                F   = rc ^ sc ^ {c3, c2, c1, CN};
                P_n = ~all_p;
                G_n = ~gen;
                CN4 = c4;
                OVR = c3 ^ c4;
            end
            OR_: begin
                F   = R | S;
                P_n = 1'b0;
                G_n = all_p;
                CN4 = ~all_p | CN;
                OVR = ~all_p | CN;
            end
            AND_, NOTRS: begin
                F   = rc & sc;
                P_n = 1'b0;
                G_n = ~any_g;
                CN4 = any_g | CN;
                OVR = any_g | CN;
            end
            EXOR, EXNOR: begin          // EXOR has R complemented
                F   = ~(rc ^ sc);
                P_n = any_g;
                G_n = g[3] | p[3]&g[2] | p[3]&p[2]&g[1] | all_p;
                CN4 = ~(g[3] | p[3]&g[2] | p[3]&p[2]&g[1] | all_p & (g[0] | ~CN));
                OVR = x2 ^ x3;
            end
            default: {F, P_n, G_n, CN4, OVR} = 8'h00;    // unreachable
        endcase
    end
endmodule
