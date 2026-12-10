`default_nettype none
// Am2903 flag outputs (Table 5): Cn+4, G/N and P/OVR. At the most
// significant slice the G and P pins carry N and OVR; some special functions
// replace the flags.
module am2903_flags (
    input  wire [3:0] DST,
    input  wire       SP_OK,
    input  wire       MSS,
    input  wire       LOGIC,
    input  wire       C3,
    input  wire       C4,
    input  wire       GRP_G,
    input  wire       GRP_P,
    input  wire       Z,
    input  wire [3:1] F,
    input  wire       S3,
    input  wire [3:1] Q,
    output wire       CN4,
    output wire       G_n_N,
    output wire       P_n_OVR
);
    wire ovr = C3 ^ C4;
    reg  cn4_r, n_r, ovr_r;
    always @* begin
        cn4_r = LOGIC ? 1'b0 : C4;
        ovr_r = LOGIC ? 1'b0 : ovr;
        n_r   = F[3];
        if (SP_OK && MSS) begin
            case (DST)
                4'h5: n_r = Z ? (F[3] ^ S3) : F[3];
                4'h8: begin cn4_r = Q[3] ^ Q[2]; ovr_r = Q[2] ^ Q[1]; n_r = Q[3]; end
                4'hA: begin cn4_r = F[3] ^ F[2]; ovr_r = F[2] ^ F[1]; end
                default: ;
            endcase
        end
    end
    assign CN4     = cn4_r;
    assign G_n_N   = MSS ? n_r   : !GRP_G;
    assign P_n_OVR = MSS ? ovr_r : !GRP_P;
endmodule
