`default_nettype none
// Parity generation: even parity per byte of Y.
module am29332_parity_gen (
    input  wire [31:0] Y,
    output wire [3:0]  PY
);
    assign PY = {^Y[31:24], ^Y[23:16], ^Y[15:8], ^Y[7:0]};
endmodule
