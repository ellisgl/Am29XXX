`default_nettype none
// Am2921 one-of-eight decoder: the output selected by C B A is active while
// E1 and E2 are LOW and E3 and E4 are HIGH.
module am2921_decoder (
    input  wire [2:0] CBA,
    input  wire       E1_n,
    input  wire       E2_n,
    input  wire       E3,
    input  wire       E4,
    output wire [7:0] DEC
);
    wire en = !E1_n && !E2_n && E3 && E4;
    assign DEC = en ? (8'd1 << CBA) : 8'd0;
endmodule
