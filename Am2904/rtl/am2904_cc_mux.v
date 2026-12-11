`default_nettype none
// Am2904 condition code multiplexer: the CT output, Table 4.
module am2904_cc_mux (
    input  wire [5:0] I,        // I5, I4 pick the source, I3-0 the test
    input  wire [3:0] U,        // uSR
    input  wire [3:0] M,        // MSR
    input  wire [3:0] ST,       // direct inputs
    output reg        CT
);
    localparam Z = 0, C = 1, N = 2, OVR = 3;
    reg [3:0] s;
    reg       t;
    always @* begin
        case (I[5:4])
            2'b00, 2'b01: s = U;
            2'b10:        s = M;
            default:      s = ST;
        endcase
        case (I[3:1])
            3'd0: t = (s[N] ^ s[OVR]) | s[Z];
            3'd1: t = s[N] ^ s[OVR];
            3'd2: t = s[Z];
            3'd3: t = s[OVR];
            // codes 8/9: C + Z and its complement, except on the direct
            // inputs, where they repeat codes C/D (note 2: "correct code as stated")
            3'd4: t = I[5:4] == 2'b11 ? ~s[C] | s[Z] : s[C] | s[Z];
            3'd5: t = s[C];
            3'd6: t = ~s[C] | s[Z];
            default: t = I[5:4] == 2'b00 ? ST[N] ^ M[N] : s[N];
        endcase
        // odd codes are the complement of the even code below them; code 1
        // reads (N xnor OVR) & ~Z = ~((N xor OVR) | Z), likewise 9 and D
        CT = t ^ I[0];
    end
endmodule
