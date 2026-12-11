`default_nettype none
// Am29516 / Am29517 product register (MSP or LSP): loads on the rising clock
// edge while EN is HIGH; FT HIGH makes it transparent (the output is the
// array's product).
module am29516_product_register (
    input  wire        CLK,
    input  wire        EN,
    input  wire        FT,
    input  wire [15:0] D,
    output wire [15:0] Q
);
    reg [15:0] R;
    always @(posedge CLK) if (EN) R <= D;
    assign Q = FT ? D : R;
endmodule
