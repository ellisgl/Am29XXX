`default_nettype none
// Am2930 auxiliary register R.
module am2930_aux_register (
    input  wire       CP,
    input  wire       LOAD,
    input  wire [3:0] D,
    output reg  [3:0] R
);
    always @(posedge CP)
        if (LOAD)
            R <= D;
endmodule
