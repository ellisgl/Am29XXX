`default_nettype none
// Am29117 16-bit data latch on the D input port (Figure 1, "D-LATCH").
//
// The original latch is transparent while DLE is HIGH and holds while it is
// LOW. As in ../Am29116/rtl/am29116_dle.v, the replica is a register plus a
// bypass: with DLE HIGH, Q follows D; with DLE LOW, Q holds what D was at the
// last rising edge of CP with DLE HIGH. That matches the latch when DLE
// changes synchronously with CP. Unlike the Am29116, the D port is never
// driven by the chip, so no own-output case is needed.
module am29117_dle (
    input  wire        CP,
    input  wire        DLE,
    input  wire [15:0] D,
    output wire [15:0] Q
);
    reg [15:0] held;

    always @(posedge CP)
        if (DLE)
            held <= D;

    assign Q = DLE ? D : held;
endmodule
