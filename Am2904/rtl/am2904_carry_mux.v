`default_nettype none
// Am2904 carry-in control multiplexer: the C0 output, Table 7.
module am2904_carry_mux (
    input  wire [1:0]  SEL,     // I12, I11
    input  wire        I5, I3, I2, I1,
    input  wire        CX,
    input  wire        UC,      // uSR carry
    input  wire        MC,      // MSR carry
    output reg         C0
);
    always @*
        case (SEL)
            2'b00: C0 = 1'b0;
            2'b01: C0 = 1'b1;
            2'b10: C0 = CX;
            default: C0 = (I5 ? MC : UC) ^ (I3 & ~I2 & ~I1);
        endcase
endmodule
