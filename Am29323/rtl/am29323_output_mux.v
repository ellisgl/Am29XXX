`default_nettype none
// Am29323 output multiplexer (Table 3): PSEL1 PSEL0 = 00 the temporary
// register, 01 P(i-1) / P(i), 10 P(i+31) / P(i+32) (FA LOW / HIGH), 11
// disables the P and PP ports. The product comes from the product register,
// or straight from the adder when FTP is HIGH.
module am29323_output_mux (
    input  wire [1:0]  PSEL,
    input  wire        FA,
    input  wire        FTP,
    input  wire [31:0] T,
    /* verilator lint_off UNUSEDSIGNAL */
    input  wire [66:0] PR,           // bits 66:64 hold accumulator overflow
    input  wire [66:0] SUM,
    /* verilator lint_on UNUSEDSIGNAL */
    output reg  [31:0] Q,
    output wire        EN            // PSEL is not 11
);
    wire [63:0] p = FTP ? SUM[63:0] : PR[63:0];
    assign EN = (PSEL != 2'b11);
    always @* begin
        case (PSEL)
            2'b00:   Q = T;
            2'b01:   Q = FA ? p[31:0]  : {p[30:0], 1'b0};
            2'b10:   Q = FA ? p[63:32] : p[62:31];
            default: Q = T;
        endcase
    end
endmodule
