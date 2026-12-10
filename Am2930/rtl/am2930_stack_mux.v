`default_nettype none
// Am2930 stack multiplexer: a push writes D (PUSH D) or PC.
module am2930_stack_mux (
    input  wire       PUSH_D,
    input  wire [3:0] D,
    input  wire [3:0] PC,
    output wire [3:0] DIN
);
    assign DIN = PUSH_D ? D : PC;
endmodule
