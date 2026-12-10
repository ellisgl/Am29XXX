`default_nettype none
// Am29112 C multiplexer: the next microprogram address. Zero during RST,
// INTVECT for an unmaskable interrupt, PC when the instruction does not run
// (forced continue), otherwise the PLA's choice.
module am29112_cmux (
    input  wire       RST,
    input  wire       UINT,
    input  wire       RUN,
    input  wire [2:0] YSEL,
    input  wire [7:0] PC,
    input  wire [7:0] D,
    input  wire [7:0] TOS,
    input  wire [7:0] SUM,
    input  wire [7:0] MW,
    input  wire [7:0] INTVECT,
    output reg  [7:0] Y
);
    always @* begin
        if (RST)       Y = 8'h00;
        else if (UINT) Y = INTVECT;
        else if (!RUN) Y = PC;
        else case (YSEL)
            3'd1:    Y = D;
            3'd2:    Y = TOS;
            3'd3:    Y = SUM;
            3'd4:    Y = MW;
            3'd5:    Y = 8'h00;
            default: Y = PC;
        endcase
    end
endmodule
