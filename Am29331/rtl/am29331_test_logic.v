`default_nettype none
// Test logic: the four derived tests from T8 (C), T9 (N), T10 (V), T11 (Z).
// TL[0] = C + Z, TL[1] = /C + Z, TL[2] = N xor V, TL[3] = (N xor V) + Z.
module am29331_test_logic (
    input  wire [3:0] T,
    output wire [3:0] TL
);
    wire c = T[0], n = T[1], v = T[2], z = T[3];
    assign TL = {(n ^ v) | z, n ^ v, !c | z, c | z};
endmodule
