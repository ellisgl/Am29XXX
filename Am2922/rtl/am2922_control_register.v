`default_nettype none
// Am2922 multiplexer select and polarity control register: four D flip-flops
// that load C, B, A and POL on the rising CP edge while RE is LOW (each
// recirculates its output while RE is HIGH), reset asynchronously by CLR LOW.
module am2922_control_register (
    input  wire       CP,
    input  wire       RE_n,
    input  wire       CLR_n,
    input  wire [2:0] SEL,          // {C, B, A}
    input  wire       POL,
    output reg  [2:0] Q_SEL,
    output reg        Q_POL
);
    always @(posedge CP or negedge CLR_n)
        if (!CLR_n) {Q_POL, Q_SEL} <= 4'b0000;
        else if (!RE_n) {Q_POL, Q_SEL} <= {POL, SEL};
endmodule
