`default_nettype none
// Am29540 butterfly counter (Figure 2): the column P and the butterfly B in
// the column. HOLD, RESET and RESET/LOAD (both to the start), and COUNT, which
// steps B and, at the bottom of a column, P, wrapping after the last column.
// P and B are clamped to the geometry, so changing the length mid-transform
// stays defined. ITCOMP and FFTCOMP flag the last butterfly of a column and of
// the transform; ODD/EVEN alternates by column and is HIGH on the last one.
module am29540_butterfly_counter (
    input  wire        CP,
    input  wire [1:0]  I,
    input  wire [3:0]  S_M1,
    input  wire [15:0] NB_M1,
    output wire [3:0]  P,           // effective column
    output wire [15:0] B,           // effective butterfly
    output wire        ITCOMP,
    output wire        FFTCOMP,
    output wire        ODD
);
    reg [3:0]  p_q;
    reg [15:0] b_q;
    assign P = p_q > S_M1 ? S_M1 : p_q;
    assign B = b_q & NB_M1;
    assign ITCOMP  = B == NB_M1;
    assign FFTCOMP = ITCOMP && P == S_M1;
    assign ODD = S_M1[0] == P[0];       // an even number of columns left

    always @(posedge CP)
        case (I)
            2'b01, 2'b10: begin p_q <= 4'd0; b_q <= 16'd0; end
            2'b11: if (ITCOMP) begin
                       b_q <= 16'd0;
                       p_q <= FFTCOMP ? 4'd0 : P + 4'd1;
                   end else begin
                       b_q <= B + 16'd1;
                       p_q <= P;
                   end
            default: ;
        endcase
endmodule
