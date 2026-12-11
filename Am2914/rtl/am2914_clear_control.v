`default_nettype none
// Am2914 clear control (1983 Figure 5): the per-interrupt clear signals.
// The M bus mux is done here, in the same process as the clear select, so a
// change of instruction cannot glitch a clear onto the level-sensitive latches.
module am2914_clear_control (
    input  wire [1:0] JK,
    input  wire       OE_M,         // the M bus is the mask register (else the M pins)
    input  wire [7:0] MK,
    input  wire [7:0] M_in,
    input  wire [2:0] X,            // vector hold register
    output reg  [7:0] CLR
);
    always @*
        case (JK)
            2'b00: CLR = 8'h00;
            2'b01: CLR = 8'h01 << X;     // the interrupt of the last vector read
            2'b10: CLR = OE_M ? MK : M_in;  // where the M bus is HIGH
            default: CLR = 8'hFF;
        endcase
endmodule
