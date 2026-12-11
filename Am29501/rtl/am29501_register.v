`default_nettype none
// Am29501 pipeline register file register (one of A1 A2 A3 B1 B2 B3): eight
// flip-flops behind a four-input mux (Tables 3-8). SEL 11 holds; 00, 01 and
// 10 load the sources the top wires for that register.
module am29501_register (
    input  wire       CP,
    input  wire [1:0] SEL,
    input  wire [7:0] S0,
    input  wire [7:0] S1,
    input  wire [7:0] S2,
    output reg  [7:0] Q
);
    always @(posedge CP)
        case (SEL)
            2'b00: Q <= S0;
            2'b01: Q <= S1;
            2'b10: Q <= S2;
            default: ;
        endcase
endmodule
