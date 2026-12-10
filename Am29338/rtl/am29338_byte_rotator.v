`default_nettype none
// Am29338 byte rotator (Figure 1; one at the input, one at the output).
// Moves 9-bit bytes (8 data + parity) between four lanes: output lane s
// takes input lane ((s - ROT) mod 4) XOR SWAP. The input rotator uses ROT
// for the queue position and SWAP for BSW (Table 3); the output rotator
// uses ROT = -(dequeue position) and SWAP = 0.
module am29338_byte_rotator (
    input  wire [35:0] IN,          // lane i: IN[9*i +: 9]
    input  wire [1:0]  ROT,
    input  wire [1:0]  SWAP,
    output wire [35:0] OUT
);
    genvar s;
    generate
        for (s = 0; s < 4; s = s + 1) begin : g_lane
            wire [1:0] src = (s[1:0] - ROT) ^ SWAP;
            assign OUT[9*s +: 9] = IN[9*src +: 9];
        end
    endgenerate
endmodule
