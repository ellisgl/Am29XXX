`default_nettype none
// Am2914 status register, incrementer and comparator (1983 Figures 6 and 8).
module am2914_status_register (
    input  wire       CP,
    input  wire [1:0] FG,
    input  wire       GE_n,
    input  wire [2:0] SB,           // the S bus
    input  wire [2:0] V,
    output reg  [2:0] ST,
    output wire       PASS          // V >= status ("PASS PRIORITY" LOW)
);
    assign PASS = V >= ST;
    always @(posedge CP)
        case (FG)
            2'b00: ST <= 3'd0;
            2'b10: ST <= V + 3'd1;
            2'b11: ST <= GE_n ? 3'd0 : SB;
            default: ;
        endcase
endmodule
