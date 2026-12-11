`default_nettype none
// Am29516 / Am29517 input register: an operand and its mode bit, loaded on
// the rising clock edge while EN is HIGH (always on the Am29516, which has a
// clock per register).
module am29516_input_register (
    input  wire        CLK,
    input  wire        EN,
    input  wire [15:0] D,
    input  wire        M,
    output reg  [15:0] Q,
    output reg         QM
);
    always @(posedge CLK)
        if (EN) {QM, Q} <= {M, D};
endmodule
