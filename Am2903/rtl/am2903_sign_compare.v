`default_nettype none
// Am2903 sign compare flip-flop (Figure B): R3 XOR F3, loaded by the divide
// special functions (A and C) while IEN is LOW.
module am2903_sign_compare (
    input  wire CP,
    input  wire EN,
    input  wire D,
    output reg  Q
);
    always @(posedge CP)
        if (EN)
            Q <= D;
endmodule
