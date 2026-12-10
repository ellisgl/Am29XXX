// Am29C327 R or S register: 64 bits plus the precision bit (S/DR, S/DS HIGH:
// single precision), loaded on the rising CLK edge when its enable is LOW.
module am29327_operand_register (
    input  wire        CLK,
    input  wire        EN_n,
    input  wire [63:0] d,
    input  wire        sd,
    output reg  [63:0] q,
    output reg         dbl
);
    always @(posedge CLK)
        if (!EN_n) begin
            q   <= d;
            dbl <= !sd;
        end
endmodule
