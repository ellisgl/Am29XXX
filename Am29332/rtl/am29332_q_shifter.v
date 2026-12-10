`default_nettype none
// Q shifter: next value of the Q register on the selected bytes.
//   QM 0 hold, 1 load R, 2 down 1 (QF[0] in at the MSB), 3 up 1 (QF[0] in at
//   bit 0), 4 down 2 (QF in at the top), 5 bit 0 <- QF[0] (all 32 bits kept)
module am29332_q_shifter (
    input  wire [2:0]  QM,
    input  wire [1:0]  QF,
    input  wire [31:0] R,
    input  wire [31:0] Q,
    input  wire [31:0] BM,
    input  wire [4:0]  MSB,
    output wire [31:0] QN
);
    reg [31:0] s;
    always @* begin
        case (QM)
            3'd1: s = R;
            3'd2: s = ((Q & BM) >> 1) | ({31'd0, QF[0]} << MSB);
            3'd3: s = {Q[30:0], QF[0]};
            3'd4: s = ((Q & BM) >> 2) | ({30'd0, QF} << (MSB - 5'd1));
            default: s = Q;
        endcase
    end
    assign QN = (QM == 3'd5) ? {Q[31:1], QF[0]} : ((s & BM) | (Q & ~BM));
endmodule
