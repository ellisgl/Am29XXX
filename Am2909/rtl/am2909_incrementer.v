`default_nettype none
// Am2909 incrementer: Y + Cn, with the carry out Cn+4 for cascading.
module am2909_incrementer (
    input  wire [3:0] Y,
    input  wire       CN,
    output wire [3:0] INC,
    output wire       CN4
);
    assign INC = Y + {3'b000, CN};
    assign CN4 = CN & (&Y);
endmodule
