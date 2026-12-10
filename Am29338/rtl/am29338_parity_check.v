`default_nettype none
// Am29338 parity check (Figure 1; one on D/PD, one on Y/PY): even parity
// over each enabled 9-bit byte (8 data bits and the parity bit).
module am29338_parity_check (
    input  wire [31:0] D,
    input  wire [3:0]  P,
    input  wire [3:0]  EN,
    output wire        ERR
);
    wire [3:0] e;
    genvar i;
    generate
        for (i = 0; i < 4; i = i + 1) begin : g_byte
            assign e[i] = EN[i] && (^D[8*i +: 8] != P[i]);
        end
    endgenerate
    assign ERR = |e;
endmodule
