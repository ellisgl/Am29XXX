`default_nettype none
// Am29112 incrementer: reads the Y bus (the interrupt vector in a vector
// cycle), or the C multiplexer while HOLD is HIGH, when the carry in is 0.
module am29112_incrementer (
    input  wire       LSS,
    input  wire       HOLD,
    input  wire       VEC,
    input  wire [7:0] CMUX,
    input  wire [7:0] Y_in,
    input  wire       PCIO_in,
    output wire [7:0] INC,
    output wire       PCIO_out
);
    wire [7:0] ybus = (VEC & ~HOLD) ? Y_in : CMUX;
    wire       ci   = ~HOLD & (LSS | PCIO_in);
    wire [8:0] i9   = {1'b0, ybus} + {8'h00, ci};
    assign INC      = i9[7:0];
    assign PCIO_out = i9[8];
endmodule
