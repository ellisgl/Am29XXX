// Am29C327 instruction register: PSEL, QSEL, TSEL, RM, I0-I13 and S/DF,
// loaded on the rising CLK edge when ENI is LOW.
module am29327_instruction_register (
    input  wire        CLK,
    input  wire        ENI_n,
    input  wire [3:0]  PSEL_d, QSEL_d, TSEL_d,
    input  wire [2:0]  RM_d,
    input  wire [13:0] I_d,
    input  wire        SDF_d,
    output reg  [3:0]  PSEL, QSEL, TSEL,
    output reg  [2:0]  RM,
    output reg  [13:0] I,
    output reg         SDF
);
    always @(posedge CLK)
        if (!ENI_n) begin
            PSEL <= PSEL_d;  QSEL <= QSEL_d;  TSEL <= TSEL_d;
            RM   <= RM_d;    I    <= I_d;     SDF  <= SDF_d;
        end
endmodule
