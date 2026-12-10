`default_nettype none
// Up/down shifter on the ALU output, then the byte merge: the selected
// bytes come from the shifted result, the rest from B, A, Q, the status
// register, zeros or the result's sign (US), or the result is the whole
// 32-bit word (US = 6).
module am29332_updown_shifter (
    input  wire [33:0] R,
    input  wire [1:0]  YM,
    input  wire        YF,
    input  wire        YFULL,
    input  wire [2:0]  US,
    input  wire [31:0] BM,
    input  wire [4:0]  MSB,
    input  wire [31:0] A,
    input  wire [31:0] B,
    input  wire [31:0] Q,
    input  wire [31:0] STR,
    output wire [31:0] Y
);
    reg [31:0] sh, un;
    always @* begin
        case (YM)
            2'd1: sh = ((R[31:0] & BM) >> 1) | ({31'd0, YF} << MSB);
            2'd2: sh = YFULL ? {R[30:0], YF} : ({R[30:0], YF} & BM);
            2'd3: sh = R[33:2] & BM;
            default: sh = R[31:0];
        endcase
        case (US)
            3'd0: un = B;
            3'd1: un = A;
            3'd2: un = Q;
            3'd3: un = STR;
            3'd5: un = {32{sh[MSB]}};
            default: un = 32'd0;
        endcase
    end
    assign Y = (US == 3'd6) ? sh : ((sh & BM) | (un & ~BM));
endmodule
