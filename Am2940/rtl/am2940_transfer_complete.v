`default_nettype none
// Am2940 transfer complete circuitry (Figure 1): DONE, open collector.
module am2940_transfer_complete (
    input  wire [1:0] MODE,
    input  wire       WCI_n,
    input  wire [7:0] WC,
    input  wire [7:0] WCR,
    input  wire [7:0] AC,
    output reg        DONE_out
);
    wire [7:0] wc_plus1 = WC + 8'd1;
    always @* begin
        case (MODE)
            2'd0:    DONE_out = WCI_n ? (WC == 8'h00) : (WC == 8'h01);
            2'd1:    DONE_out = WCI_n ? (WC == WCR) : (wc_plus1 == WCR);
            2'd2:    DONE_out = (WC == AC);
            default: DONE_out = 1'b0;
        endcase
    end
endmodule
