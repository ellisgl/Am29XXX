`default_nettype none
// Am29521 register file (Figure 1): four 8-bit registers on CLK. Unlike the
// Am29520, I = 2 and I = 1 only overwrite the first level.
//   I = 2: D -> A1
//   I = 1: D -> B1
//   I = 0: D -> A1 -> A2 -> B1 -> B2 (single four-level)
//   I = 3: hold
module am29521_registers (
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
            2'd1: B1 <= D;
            2'd2: A1 <= D;
            default: ;
        endcase
endmodule
