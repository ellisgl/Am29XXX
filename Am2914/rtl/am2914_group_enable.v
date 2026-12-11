`default_nettype none
// Am2914 lowest group enabled flip-flop (1983 Figure 7). Its output is the
// GS pin: LOW marks the group holding the lowest accepted priority.
module am2914_group_enable (
    input  wire       CP,
    input  wire [1:0] LM,
    input  wire       GAR_n,
    input  wire       GE_n,
    input  wire       DET,
    input  wire       GAS,
    input  wire       ID_n,
    output reg        GS_n
);
    always @(posedge CP)
        case (LM)
            // update (read vector): HIGH if no group advance is received and
            // nothing is detected here, if this group sends one, or if it is disabled
            2'b00: GS_n <= (GAR_n & ~DET) | GAS | ~ID_n;
            2'b10: GS_n <= GAR_n;
            2'b11: GS_n <= GE_n;
            default: ;
        endcase
endmodule
