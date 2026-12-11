`default_nettype none
// Am2958 group of four inverting three-state buffers sharing one enable:
// Y = NOT A while G is LOW.
module am2958_buffer (
    input  wire       G_n,
    input  wire [3:0] A,
    output wire [3:0] Y,
    output wire       Y_oe
);
    assign Y    = ~A;
    assign Y_oe = !G_n;
endmodule
