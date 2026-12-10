`default_nettype none
// Am29323 temporary register input multiplexer (Table 2), from the product
// register: TSEL FA = 00 P(i-1), 01 P(i), 10 P(i+31), 11 P(i+32).
module am29323_t_mux (
    input  wire        TSEL,
    input  wire        FA,
    /* verilator lint_off UNUSEDSIGNAL */
    input  wire [66:0] PR,           // bits 66:64 hold accumulator overflow
    /* verilator lint_on UNUSEDSIGNAL */
    output reg  [31:0] Q
);
    always @* begin
        case ({TSEL, FA})
            2'b00:   Q = {PR[30:0], 1'b0};
            2'b01:   Q = PR[31:0];
            2'b10:   Q = PR[62:31];
            default: Q = PR[63:32];
        endcase
    end
endmodule
