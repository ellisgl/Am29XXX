`default_nettype none
// Am29337 limit register (block diagram: LOWER BOUND, UPPER BOUND): loads D on
// the rising CP edge while EN is HIGH.
module am29337_register (
    input  wire        CP,
    input  wire        EN,
    input  wire [15:0] D,
    output reg  [15:0] Q
);
    always @(posedge CP)
        if (EN)
            Q <= D;
endmodule
