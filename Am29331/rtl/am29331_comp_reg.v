`default_nettype none
// Comparison register R and its enable: SET loads R from D and enables,
// CLEAR and reset disable.
module am29331_comp_reg (
    input  wire        CP,
    input  wire        EN,
    input  wire        RST,
    input  wire        SET,
    input  wire        CLR,
    input  wire [15:0] D,
    output reg  [15:0] R,
    output reg         ENABLED
);
    always @(posedge CP)
        if (EN) begin
            if (RST || CLR) ENABLED <= 1'b0;
            else if (SET) begin R <= D; ENABLED <= 1'b1; end
        end
endmodule
