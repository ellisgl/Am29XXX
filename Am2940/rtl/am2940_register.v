`default_nettype none
// Am2940 eight-bit register: the address register and the word count
// register, which hold the initial values for REINITIALIZE.
module am2940_register (
    input  wire       CP,
    input  wire       LOAD,
    input  wire [7:0] D,
    output reg  [7:0] Q
);
    always @(posedge CP)
        if (LOAD)
            Q <= D;
endmodule
