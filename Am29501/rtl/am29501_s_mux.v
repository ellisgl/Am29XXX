`default_nettype none
// Am29501 ALU S operand select (Table 11, I28-I26): a register, MSP (the MI
// port) or LSP (the MIO port). SEOUT is the S operand's sign bit.
module am29501_s_mux (
    input  wire [2:0] SEL,
    input  wire [7:0] A1, A2, A3, B1, B2, B3,
    input  wire [7:0] MI,
    input  wire [7:0] MIO,
    output reg  [7:0] S,
    output wire       SEOUT
);
    always @* case (SEL)
        3'd0: S = A1;
        3'd1: S = A2;
        3'd2: S = A3;
        3'd3: S = B1;
        3'd4: S = B2;
        3'd5: S = B3;
        3'd6: S = MI;
        default: S = MIO;
    endcase
    assign SEOUT = S[7];
endmodule
