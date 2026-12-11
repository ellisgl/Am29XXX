`default_nettype none
// Am2950/2951 FR or FS flag flip-flop: set on CP's rising edge while CE is
// LOW, cleared on CLR's rising edge. The two clocks each own one flip-flop
// and the flag is their XOR: a set makes them differ, a clear makes them
// equal.
module am2950_flag (
    input  wire CP,
    input  wire CE_n,
    input  wire CLR,
    output wire F
);
    reg s, c;
    always @(posedge CP)  if (!CE_n) s <= ~c;
    always @(posedge CLR) c <= s;
    assign F = s ^ c;
endmodule
