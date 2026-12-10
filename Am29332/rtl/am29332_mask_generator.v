`default_nettype none
// Mask generator: a field of WIDTH ones (0 = 32) upshifted by the position;
// bits moved past bit 31 are lost (no wraparound). FM is at POS[4:0], FM0
// at bit 0.
module am29332_mask_generator (
    input  wire [4:0]  POS,
    input  wire [4:0]  WIDTH,
    output wire [31:0] FM,
    output wire [31:0] FM0
);
    wire [31:0] ones = (WIDTH == 5'd0) ? 32'hFFFFFFFF : ((32'd1 << WIDTH) - 32'd1);
    assign FM0 = ones;
    assign FM  = ones << POS;
endmodule
