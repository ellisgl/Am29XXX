`default_nettype none
// Am2940 instruction decoder (Table I).
module am2940_decoder (
    input  wire [2:0] I,
    output wire       WR_CR,
    output wire       LD_ADDR,
    output wire       LD_WCNT,
    output wire       REIN,
    output wire       CNT,
    output wire [1:0] YSEL,        // data multiplexer: 1 CR, 2 WC, 3 AC
    output wire       D_OE
);
    localparam WRCR = 3'd0, RDCR = 3'd1, RDWC = 3'd2, RDAC = 3'd3,
               REIN_ = 3'd4, LOAD = 3'd5, LDWC = 3'd6, ENCT = 3'd7;
    assign WR_CR   = (I == WRCR);
    assign LD_ADDR = (I == LOAD);
    assign LD_WCNT = (I == LDWC);
    assign REIN    = (I == REIN_);
    assign CNT     = (I == ENCT);
    assign YSEL    = (I == RDCR) ? 2'd1 : (I == RDWC) ? 2'd2 : 2'd3;
    assign D_OE    = (I == RDCR) || (I == RDWC) || (I == RDAC);
endmodule
