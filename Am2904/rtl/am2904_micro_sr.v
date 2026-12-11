`default_nettype none
// Am2904 micro status register (uSR), Table 1 / Map 1.
// Status vectors are {OVR, N, C, Z} (bit 0 = Z). Rising-edge D flip-flops.
module am2904_micro_sr (
    input  wire       CP,
    input  wire       CEu_n,    // LOW: the uSR may change
    input  wire [5:0] I,        // I5..I0
    input  wire [3:0] ST,       // direct status inputs {IOVR, IN, IC, IZ}
    input  wire [3:0] M,        // MSR contents
    output reg  [3:0] U
);
    localparam C = 1, OVR = 3;
    reg [3:0] d;
    always @* begin
        d = ST;                                  // all other codes: load direct
        case (I)
            6'o00, 6'o02: d = M;                 // load MSR to uSR / register swap
            6'o01: d = 4'b1111;                  // set uSR
            6'o03: d = 4'b0000;                  // reset uSR
            6'o06, 6'o07: d[OVR] = ST[OVR] | U[OVR];        // overflow retain
            6'o30, 6'o31, 6'o50, 6'o51, 6'o70, 6'o71: d[C] = ~ST[C];  // carry invert
            default: if (I[5:3] == 3'o1) begin   // 10-17: bit operations
                d = U;
                d[I[2:1]] = I[0];                // 1x: Z, C, N, OVR in that order
            end
        endcase
    end
    always @(posedge CP)
        if (!CEu_n) U <= d;
endmodule
