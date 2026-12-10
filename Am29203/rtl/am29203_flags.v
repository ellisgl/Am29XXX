`default_nettype none
// Am29203 flag outputs (Table 5): Cn+4, G/N and P/OVR. At the most
// significant slice the G and P pins carry N and OVR; some special functions
// replace the flags.
module am29203_flags (
    input  wire [3:0] DST,
    input  wire       SP_OK,       // a special function
    input  wire       MP,          // multiprecision BCD <-> binary (I4 HIGH)
    input  wire       DG,          // BCD add: decimal generate, propagate
    input  wire       DP,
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
    // BCD add shows the decimal G and P on every slice (Notes 8, 9); the
    // multiprecision conversions force Cn+4 and P/OVR LOW on every slice.
    wire bcd_add = SP_OK && DST == 4'hB;
    assign CN4     = MP ? 1'b0 : cn4_r;
    assign G_n_N   = bcd_add ? !DG : (MSS ? n_r : !GRP_G);
    assign P_n_OVR = MP ? 1'b0 : bcd_add ? !DP : (MSS ? ovr_r : !GRP_P);
endmodule
