`default_nettype none
// Am29323 multiplier input multiplexer (one each for X and Y): the A register
// (SEL HIGH) or the B register (SEL LOW), or the input bus itself when the
// feedthrough control FT is HIGH.
module am29323_input_mux (
    input  wire        FT,
    input  wire        SEL,
    input  wire [31:0] BUS,
    input  wire [31:0] A,
    input  wire [31:0] B,
    output wire [31:0] Q
);
    assign Q = FT ? BUS : (SEL ? A : B);
endmodule
