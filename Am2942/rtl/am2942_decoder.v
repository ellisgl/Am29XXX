`default_nettype none
// Am2942 instruction decoder (Figure 4). IE_n HIGH disables I0-I2 but not
// I3: the chip then runs ENABLE COUNTERS, and the data multiplexer shows the
// address counter (I3 LOW) or the word counter (I3 HIGH). Instructions 8-F
// also enable the counter they do not load.
module am2942_decoder (
    input  wire [3:0] I,
    input  wire       IE_n,
    output wire       WR_CR,
    output wire       LD_ADDR,
    output wire       LD_WCNT,
    output wire       AC_REIN,
    output wire       WC_REIN,
    output wire       AC_CNT,
    output wire       WC_CNT,
    output reg  [1:0] YSEL         // 0 FF, 1 CR, 2 WC, 3 AC
);
    wire       tc = I[3];                    // timer/counter group (8-F)
    wire [2:0] op = I[2:0];
    wire       en = !IE_n;

    assign WR_CR   = en && op == 3'd0;                          // 0, 8
    assign LD_ADDR = en && op == 3'd5;                          // 5, D
    assign LD_WCNT = en && op == 3'd6;                          // 6, E
    assign AC_REIN = en && (op == 3'd4 || (tc && op == 3'd1));  // 4, 9, C
    assign WC_REIN = en && (op == 3'd4 || (tc && op == 3'd7));  // 4, C, F
    // ENABLE COUNTERS (7), disabled instructions, and the T/C instructions
    // that leave a counter alone.
    assign AC_CNT  = !en || (!tc ? op == 3'd7 :
                     (op != 3'd1 && op != 3'd4 && op != 3'd5));
    assign WC_CNT  = !en || (!tc ? op == 3'd7 :
                     (op == 3'd0 || op == 3'd1 || op == 3'd2 || op == 3'd3 || op == 3'd5));

    always @* begin
        if (!en)
            YSEL = tc ? 2'd2 : 2'd3;
        else case ({tc, op})
            4'h0, 4'h6, 4'hE:               YSEL = 2'd0;
            4'h1, 4'h8:                     YSEL = 2'd1;
            4'h2, 4'h5, 4'hA, 4'hD, 4'hF:   YSEL = 2'd2;
            default:                        YSEL = 2'd3;   // 3, 4, 7, 9, B, C
        endcase
    end
endmodule
