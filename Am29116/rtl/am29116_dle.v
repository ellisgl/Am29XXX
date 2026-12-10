`default_nettype none
// 16-bit data latch on the Y bus input.
//
// The original part has a true transparent latch: it passes D through while
// DLE is HIGH and holds when DLE goes LOW. Latches are a poor fit for FPGAs,
// so this is a flop plus a bypass mux:
//   DLE HIGH: Q follows D combinationally (transparent)
//   DLE LOW:  Q holds the value captured at the last rising CP edge with DLE HIGH
// This matches the real latch as long as DLE changes synchronously with CP
// (as microcode-driven control does), so the value held is the one on Y at the
// clock edge where DLE goes LOW.
//
// OWN = 1 means the chip itself is driving the Y pins (OEy_n LOW), so the
// latch input is the chip's own ALU output, D_OWN. That value is captured but
// not passed through, which would form a combinational loop (ALU -> Y -> latch
// -> ALU). On the real part, reading D in that situation is not meaningful;
// capturing the chip's own output into the latch still works.
module am29116_dle (
    input  wire        CP,
    input  wire        DLE,
    input  wire [15:0] D,       // Y pins, driven externally
    input  wire        OWN,     // 1 while the chip drives the Y pins
    input  wire [15:0] D_OWN,   // chip's own Y output
    output wire [15:0] Q
);
    reg [15:0] held;

    always @(posedge CP)
        if (DLE)
            held <= OWN ? D_OWN : D;

    assign Q = (DLE && !OWN) ? D : held;
endmodule
