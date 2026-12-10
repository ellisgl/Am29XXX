`default_nettype none
// Am29112 A multiplexer: the adder operands. PC-relative branches add the
// displacement to PC; multiway-relative branches add M (if CR(1) enables
// multiway) to D. Also the multiway-substitute address (M in the four LSBs).
module am29112_amux (
    input  wire       REL,
    input  wire       MW_EN,        // CR(1)
    input  wire [7:0] PC,
    input  wire [7:0] D,
    input  wire [7:0] DISP,
    input  wire [3:0] M,
    output wire [7:0] A,
    output wire [7:0] B,
    output wire [7:0] MW
);
    assign A  = REL ? PC   : D;
    assign B  = REL ? DISP : (MW_EN ? {4'h0, M} : 8'h00);
    assign MW = MW_EN ? {D[7:4], M} : D;
endmodule
