`default_nettype none
// Am2940 control register: CR1..0 = control mode, CR2 = 1 address counts
// down. Loaded from D2..D0 by WRITE CONTROL REGISTER.
module am2940_control_register (
    input  wire       CP,
    input  wire       LOAD,
    input  wire [2:0] D,
    output reg  [2:0] CR
);
    always @(posedge CP)
        if (LOAD)
            CR <= D;
endmodule
