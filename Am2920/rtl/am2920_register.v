`default_nettype none
// Am2920 register: eight D flip-flops loaded on CP's rising edge while E is
// LOW, cleared asynchronously while CLR is LOW.
module am2920_register (
    input  wire       CP,
    input  wire       CLR_n,
    input  wire       E_n,
    input  wire [7:0] D,
    output reg  [7:0] Q
);
    always @(posedge CP or negedge CLR_n)
        if (!CLR_n)    Q <= 8'h00;
        else if (!E_n) Q <= D;
endmodule
