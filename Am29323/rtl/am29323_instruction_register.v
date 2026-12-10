`default_nettype none
// Am29323 instruction register: XSEL, YSEL, TCX, TCY, ACC0, ACC1, RND.
// Loaded while ENI is LOW; transparent while FTI is HIGH.
module am29323_instruction_register (
    input  wire       CLK,
    input  wire       ENI_n,
    input  wire       FTI,
    input  wire [6:0] D,             // {RND, ACC1, ACC0, TCY, TCX, YSEL, XSEL}
    output wire [6:0] Q
);
    reg [6:0] R;
    assign Q = FTI ? D : R;
    always @(posedge CLK)
        if (!ENI_n)
            R <= D;
endmodule
