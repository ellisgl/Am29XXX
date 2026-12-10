`default_nettype none
// Counter (16 bits; a count of zero means 65,536 iterations). C_IS_1 is the
// End-for test.
module am29331_counter (
    input  wire        CP,
    input  wire        EN,
    input  wire [15:0] D,
    output reg  [15:0] C,
    output wire        C_IS_1
);
    assign C_IS_1 = C == 16'd1;
    always @(posedge CP)
        if (EN) C <= D;
endmodule
