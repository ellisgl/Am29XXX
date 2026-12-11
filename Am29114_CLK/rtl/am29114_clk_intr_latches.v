`default_nettype none
// Am29114_CLK interrupt latches: the Am29114's S-R latches as a register
// CATCH, sampled on the rising CP edge. Requests are seen when INT is LOW at a
// clock edge (synchronise and stretch asynchronous requests first).
//   REQ = IM ? NOT INT : NOT INT | CATCH & NOT (IR | RESET);  CATCH <= REQ
module am29114_clk_intr_latches (
    input  wire       CP,
    input  wire       IM,
    input  wire       RESET,
    input  wire [7:0] INT_n,
    input  wire [7:0] IR,
    output wire [7:0] REQ
);
    reg [7:0] CATCH;
    assign REQ = IM ? ~INT_n : ~INT_n | (CATCH & ~(IR | {8{RESET}}));
    always @(posedge CP) CATCH <= REQ;
endmodule
