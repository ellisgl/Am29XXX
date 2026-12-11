`default_nettype none
// Am2914 vector hold register and vector clear enable flip-flop (1983 Figure 2).
module am2914_vector_hold (
    input  wire       CP,
    input  wire [1:0] NR,
    input  wire [2:0] V,
    input  wire       PASS_ALL,
    output reg  [2:0] X,
    output reg        VCE
);
    always @(posedge CP) begin
        if (NR[1]) X <= V;
        case (NR)
            2'b00: VCE <= 1'b0;
            2'b10: VCE <= PASS_ALL;
            default: ;
        endcase
    end
endmodule
