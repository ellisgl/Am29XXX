`default_nettype none
// Am29501 ALU R operand select (Table 10, I25-I23): a register, the SEIN
// sign extension bussed to all bits, or zero.
module am29501_r_mux (
    input  wire [2:0] SEL,
    input  wire [7:0] A1, A2, A3, B1, B2, B3,
    input  wire       SEIN,
    output reg  [7:0] R
);
    always @* case (SEL)
        3'd0: R = A1;
        3'd1: R = A2;
        3'd2: R = A3;
        3'd3: R = B1;
        3'd4: R = B2;
        3'd5: R = B3;
        3'd6: R = {8{SEIN}};
        default: R = 8'h00;
    endcase
endmodule
