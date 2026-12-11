`default_nettype none
// Am2914 interrupt detect and 8-input priority encoder (1983 Figure 4):
// V is the highest numbered unmasked interrupt (0 when there is none).
module am2914_priority_encoder (
    input  wire [7:0] INR,
    input  wire [7:0] MK,
    output wire       DET,
    output reg  [2:0] V
);
    wire [7:0] r = INR & ~MK;
    assign DET = |r;
    integer k;
    always @* begin
        V = 3'd0;
        for (k = 0; k < 8; k = k + 1)
            if (r[k]) V = k[2:0];
    end
endmodule
