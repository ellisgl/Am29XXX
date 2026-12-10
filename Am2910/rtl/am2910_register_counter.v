`default_nettype none
// Am2910 register/counter: loads D or counts down on the rising edge of CP.
module am2910_register_counter (
    input  wire        CP,
    input  wire [1:0]  RC,         // 0 hold, 1 decrement, 2 load
    input  wire [11:0] D,
    output reg  [11:0] R
);
    always @(posedge CP) begin
        case (RC)
            2'd2:    R <= D;
            2'd1:    R <= R - 1'b1;
            default: R <= R;
        endcase
    end
endmodule
