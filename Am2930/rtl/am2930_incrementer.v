`default_nettype none
// Am2930 incrementer: X + Ci (Ci inhibited by HOLD and SUSPEND), with carry out.
module am2930_incrementer (
    input  wire [3:0] X,
    input  wire       CI,
    output wire [3:0] INC,
    output wire       CI4
);
    wire [4:0] i5  = {1'b0, X} + {4'b0000, CI};
    assign INC = i5[3:0];
    assign CI4 = i5[4];
endmodule
