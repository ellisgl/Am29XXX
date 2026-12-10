`default_nettype none
// Am29112 DWIDTH register and the displacement it selects: the low DWIDTH
// bits of D (above 8 counts as 8), zero-extended for the forward relative
// branches and one-extended for the backward ones.
module am29112_dwidth (
    input  wire       CP,
    input  wire       LD_D,
    input  wire       LD_TOS,
    input  wire [7:0] D,
    input  wire [3:0] TOS,
    input  wire       NEG,
    output reg  [3:0] DW,
    output wire [7:0] DISP
);
    wire [3:0] dwe   = (DW > 4'd8) ? 4'd8 : DW;
    wire [7:0] dmask = (dwe == 4'd8) ? 8'hFF : (8'h01 << dwe) - 8'h01;
    assign DISP = (D & dmask) | (NEG ? ~dmask : 8'h00);

    always @(posedge CP)
        if (LD_D)        DW <= D[3:0];
        else if (LD_TOS) DW <= TOS;
endmodule
