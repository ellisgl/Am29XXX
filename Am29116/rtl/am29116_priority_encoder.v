`default_nettype none
// Priority encoder for the PRIORITIZE instructions.
//
// The operand R is ANDed with the complement of MASK; a 1 in MASK removes that
// bit from consideration. The output is the position code of the highest 1:
//   Word mode: none -> 0, bit 15 -> 1, bit 14 -> 2, ... bit 0 -> 16
//   Byte mode: bits 15..8 ignored; none -> 0, bit 7 -> 1, ... bit 0 -> 8
// Y[15:5] are always zero.
module am29116_priority_encoder (
    input  wire [15:0] R,
    input  wire [15:0] MASK,
    input  wire        BYTE,
    output wire [15:0] Y
);
    wire [15:0] d = R & ~MASK;
    reg  [4:0]  code;
    integer k;

    // Scan from bit 0 upward so the highest set bit is the last assignment.
    always @* begin
        code = 5'd0;
        for (k = 0; k < 16; k = k + 1) begin
            if (d[k] && (!BYTE || k < 8)) begin
                code = (BYTE ? 5'd8 : 5'd16) - k[4:0];
            end
        end
    end

    assign Y = {11'b0, code};
endmodule
