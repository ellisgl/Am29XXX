`default_nettype none
// Am2910 incrementer: Y + CI.
module am2910_incrementer (
    input  wire [11:0] Y,
    input  wire        CI,
    output wire [11:0] INC
);
    assign INC = Y + {11'd0, CI};
endmodule
