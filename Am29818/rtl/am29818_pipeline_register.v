`default_nettype none
// Am29818 pipeline register: loads on the rising PCLK edge.
module am29818_pipeline_register (
    input  wire       PCLK,
    input  wire [7:0] PD,
    output reg  [7:0] P
);
    always @(posedge PCLK) P <= PD;
endmodule
