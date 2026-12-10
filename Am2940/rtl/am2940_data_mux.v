`default_nettype none
// Am2940 data multiplexer: all ones, the control register (D3-D7 HIGH,
// Table I note 1), the word counter or the address counter.
module am2940_data_mux (
    input  wire [1:0] YSEL,        // 0 FF, 1 CR, 2 WC, 3 AC
    input  wire [2:0] CR,
    input  wire [7:0] WC,
    input  wire [7:0] AC,
    output reg  [7:0] Y
);
    always @* begin
        case (YSEL)
            2'd0:    Y = 8'hFF;
            2'd1:    Y = {5'b11111, CR};
            2'd2:    Y = WC;
            default: Y = AC;
        endcase
    end
endmodule
