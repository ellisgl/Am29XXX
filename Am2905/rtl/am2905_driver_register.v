`default_nettype none
// Am2905/Am2906 driver register: four D flip-flops behind a two-input mux,
// A when S is LOW and B when S is HIGH, loaded on DRCP's rising edge. I is the
// selected input (the Am2906 makes parity from it).
module am2905_driver_register (
    input  wire       DRCP,
    input  wire       S,
    input  wire [3:0] A,
    input  wire [3:0] B,
    output wire [3:0] I,
    output reg  [3:0] D
);
    assign I = S ? B : A;
    always @(posedge DRCP) D <= I;
endmodule
