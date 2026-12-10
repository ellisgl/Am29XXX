`default_nettype none
// Am29112 eight-bit register: INTVECT (loaded by LDINTV) and INTRTN (loaded
// with the C multiplexer output on every clock).
module am29112_register (
    input  wire       CP,
    input  wire       LOAD,
    input  wire [7:0] D,
    output reg  [7:0] Q
);
    always @(posedge CP)
        if (LOAD)
            Q <= D;
endmodule
