`default_nettype none
// Am29112 adder: A + B, the carry in from the LSS over ACIO in a cascade.
module am29112_adder (
    input  wire       LSS,
    input  wire [7:0] A,
    input  wire [7:0] B,
    input  wire       ACIO_in,
    output wire [7:0] SUM,
    output wire       ACIO_out
);
    wire [8:0] s9 = {1'b0, A} + {1'b0, B} + {8'h00, LSS ? 1'b0 : ACIO_in};
    assign SUM      = s9[7:0];
    assign ACIO_out = s9[8];
endmodule
