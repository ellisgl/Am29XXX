`default_nettype none
// Am29520 register file (Figure 1): four 8-bit registers on CLK.
//   I = 2: D -> A1 -> A2      (dual two-level, A side)
//   I = 1: D -> B1 -> B2      (dual two-level, B side)
//   I = 0: D -> A1 -> A2 -> B1 -> B2 (single four-level)
//   I = 3: hold
module am29520_registers (
    input  wire       CLK,
    input  wire [1:0] I,
    input  wire [7:0] D,
    output reg  [7:0] A1,
    output reg  [7:0] A2,
    output reg  [7:0] B1,
    output reg  [7:0] B2
);
    always @(posedge CLK)
        case (I)
            2'd0: begin A1 <= D; A2 <= A1; B1 <= A2; B2 <= B1; end
            2'd1: begin B1 <= D; B2 <= B1; end
            2'd2: begin A1 <= D; A2 <= A1; end
            default: ;
        endcase
endmodule
