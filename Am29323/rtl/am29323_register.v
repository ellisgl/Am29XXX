`default_nettype none
// Am29323 data register with an active-LOW clock enable: XA, XB, YA, YB, the
// product register (67 bits) and the temporary register.
module am29323_register #(
    parameter W = 32
) (
    input  wire         CLK,
    input  wire         EN_n,
    input  wire [W-1:0] D,
    output reg  [W-1:0] Q
);
    always @(posedge CLK)
        if (!EN_n)
            Q <= D;
endmodule
