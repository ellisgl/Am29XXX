`default_nettype none
// Am2910 multiplexer: the next address from uPC, the register/counter R, the
// stack F, D, or zero (JZ).
module am2910_mux (
    input  wire [2:0]  YSEL,       // 0 uPC, 1 R, 2 F, 3 D, 4 zero
    input  wire [11:0] UPC,
    input  wire [11:0] R,
    input  wire [11:0] F,
    input  wire [11:0] D,
    output reg  [11:0] Y
);
    always @* begin
        case (YSEL)
            3'd1:    Y = R;
            3'd2:    Y = F;
            3'd3:    Y = D;
            3'd4:    Y = 12'h000;
            default: Y = UPC;
        endcase
    end
endmodule
