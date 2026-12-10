`default_nettype none
// Am2909 multiplexer: S1 S0 = 0 uPC, 1 address register, 2 STK0, 3 D.
module am2909_mux (
    input  wire [1:0] S,
    input  wire [3:0] UPC,
    input  wire [3:0] AR,
    input  wire [3:0] STK0,
    input  wire [3:0] D,
    output reg  [3:0] X
);
    always @* begin
        case (S)
            2'd0:    X = UPC;
            2'd1:    X = AR;
            2'd2:    X = STK0;
            default: X = D;
        endcase
    end
endmodule
