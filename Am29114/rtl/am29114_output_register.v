`default_nettype none
// Am29114 vector output register: the encoded request, every clock.
module am29114_output_register (
    input  wire       CP,
    input  wire [2:0] V,
    output reg  [2:0] OUT
);
    always @(posedge CP) OUT <= V;
endmodule
