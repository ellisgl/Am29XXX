`default_nettype none
// Am2910 microprogram counter register: loads the incrementer on every
// rising edge of CP.
module am2910_upc (
    input  wire        CP,
    input  wire [11:0] D,
    output reg  [11:0] Q
);
    always @(posedge CP)
        Q <= D;
endmodule
