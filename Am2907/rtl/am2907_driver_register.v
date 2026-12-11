`default_nettype none
// Am2907 driver register: four D flip-flops loaded from A on DRCP's rising
// edge (no input mux).
module am2907_driver_register (
    input  wire       DRCP,
    input  wire [3:0] A,
    output reg  [3:0] D
);
    always @(posedge DRCP) D <= A;
endmodule
