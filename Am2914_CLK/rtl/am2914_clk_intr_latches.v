`default_nettype none
// Am2914_CLK interrupt "latches" and interrupt register: the Am2914's
// pulse-catching latches become flip-flops that hold a request caught at a
// clock edge until it is cleared. P is sampled on the rising CP edge, so a
// request must be LOW across an edge (synchronous FPGA inputs always are).
// With LB HIGH the requests are levels, as on the Am2914.
module am2914_clk_intr_latches (
    input  wire       CP,
    input  wire       LB,
    input  wire [7:0] P_n,
    input  wire [7:0] CLR,          // per-interrupt clear (clear control)
    output reg  [7:0] INR
);
    reg  [7:0] catch;
    wire [7:0] lat = LB ? ~P_n : ~P_n | (catch & ~CLR);   // the latch value this cycle
    always @(posedge CP) begin
        catch <= lat;
        INR   <= lat & ~CLR;
    end
endmodule
