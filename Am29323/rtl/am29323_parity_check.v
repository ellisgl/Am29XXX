`default_nettype none
// Am29323 byte parity checker (one each for X and Y): even parity, so a byte
// and its parity bit must hold an even number of ones. ERR is HIGH when any
// of the four bytes fails.
module am29323_parity_check (
    input  wire [31:0] D,
    input  wire [3:0]  P,
    output wire        ERR
);
    assign ERR = (^D[7:0] ^ P[0]) | (^D[15:8] ^ P[1]) |
                 (^D[23:16] ^ P[2]) | (^D[31:24] ^ P[3]);
endmodule
